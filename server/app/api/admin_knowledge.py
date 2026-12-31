"""管理端：字段字典 + 枚举 + 口径字典（docs/04 §5.2~§5.4）。"""

from fastapi import APIRouter, Depends, Query, Request
from pydantic import Field
from sqlalchemy import func, or_, select

from app.api.query_utils import QueryFilters, ensure_ds_id
from app.core.db import PlatformSession
from app.core.errors import BizError
from app.core.response import api_success
from app.core.schemas import CamelModel
from app.core.security import require_admin
from app.core.time_utils import format_dt
from app.models import Glossary
from app.services import dict_service, enum_service

router = APIRouter(prefix="/admin", tags=["管理端-知识库"], dependencies=[Depends(require_admin)])


# ---------- 请求模型 ----------
class TableUpdate(CamelModel):
    business_name: str | None = None
    is_common: bool | None = None
    # 表池状态：0未纳入 1核心表(注入prompt) 2关注(可见不注入)
    pool_status: int | None = None
    # 大表必填过滤字段（逗号分隔，空串清空，不传不更新）
    required_filter_cols: str | None = None


class ColumnUpdate(CamelModel):
    business_name: str | None = None
    review_status: int | None = None
    is_enum: bool | None = None
    # 该字段对应的代码类型（如 psVoltCode）；""=清空映射，不传=不更新
    code_type: str | None = None
    # 显式清空中文名（null/空字符串默认视为"不更新"，防止前端整行回传导致数据丢失）
    clear_business_name: bool | None = None
    # 审核通过且字段没中文名时，是否采用 ai_suggest（显式开关，不做隐式复制）
    accept_ai_suggest: bool | None = None


class BatchReview(CamelModel):
    ids: list[int] = Field(default_factory=list)
    review_status: int = 1
    # 批量通过时是否把 ai_suggest 复制成 business_name（显式开关，默认不复制）
    accept_ai_suggest: bool = False


class AiSuggestRequest(CamelModel):
    table_names: list[str] | None = None


class EnumSampleRequest(CamelModel):
    table_name: str
    column_name: str


class EnumAiLabelRequest(CamelModel):
    table_name: str
    column_name: str


class EnumUpdate(CamelModel):
    enum_label: str | None = None
    review_status: int | None = None


class CodeCreate(CamelModel):
    ds_id: int | None = None
    code_type: str = ""
    code_value: str = ""
    code_name: str = ""
    parent_value: str | None = None


class CodeUpdate(CamelModel):
    code_name: str | None = None
    review_status: int | None = None
    parent_value: str | None = None
    # 显式传了要报错（业务键不允许改）
    code_type: str | None = None
    code_value: str | None = None


class GlossaryCreate(CamelModel):
    term: str = ""
    synonyms: str | None = None
    definition: str = ""
    sql_hint: str | None = None
    related_tables: str | None = None
    enabled: bool = True
    # 0=全局通用口径；非空=某个知识库专属（允许不同库同名）
    ds_id: int = 0


class GlossaryUpdate(CamelModel):
    term: str | None = None
    synonyms: str | None = None
    definition: str | None = None
    sql_hint: str | None = None
    related_tables: str | None = None
    enabled: bool | None = None
    ds_id: int | None = None


# ---------- 表字典 ----------
@router.get("/dict/schemas", summary="知识库 Schema 列表")
def list_dict_schemas(request: Request):
    filters = QueryFilters(request, {"ds_id": ("dsId", "ds_id")})
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(dict_service.list_schemas(ds_id))


@router.get("/dict/tables", summary="表字典列表")
def list_dict_tables(request: Request):
    filters = QueryFilters(
        request,
        {
            "page": ("page",),
            "size": ("size",),
            "keyword": ("keyword",),
            "review_status": ("reviewStatus", "review_status"),
            "ds_id": ("dsId", "ds_id"),
            "schema_name": ("schemaName", "schema_name"),
        },
    )
    return api_success(
        dict_service.list_tables(
            filters.int("page", 1) or 1,
            filters.int("size", 20) or 20,
            filters.str("keyword"),
            filters.int("review_status"),
            filters.int("ds_id"),
            schema_name=filters.str("schema_name"),
        )
    )


@router.put("/dict/tables/{table_id}", summary="修改表中文名/常用标记/表池状态/必填过滤字段")
def update_dict_table(table_id: int, request: TableUpdate):
    return api_success(
        dict_service.update_table(
            table_id,
            request.business_name,
            request.is_common,
            request.pool_status,
            required_filter_cols=request.required_filter_cols,
        )
    )


# ---------- 字段字典 ----------
@router.get("/dict/columns", summary="字段字典列表（含 AI 建议）")
def list_dict_columns(request: Request):
    # 兼容 ?tableName= 与 ?table_name=；不认识的参数记 WARNING，绝不静默返回全量
    filters = QueryFilters(
        request,
        {
            "table_name": ("tableName", "table_name"),
            "review_status": ("reviewStatus", "review_status"),
            "page": ("page",),
            "size": ("size",),
            "ds_id": ("dsId", "ds_id"),
            "schema_name": ("schemaName", "schema_name"),
        },
    )
    # dsId 不传 = 默认知识库（避免未来同名表跨库串数据）
    ds_id = filters.int("ds_id")
    if ds_id is None:
        from app.services.schema_context import schema_context

        ds_id = schema_context.default_ds_id()
    return api_success(
        dict_service.list_columns(
            filters.str("table_name"),
            filters.int("review_status"),
            filters.int("page", 1) or 1,
            filters.int("size", 100) or 100,
            ds_id,
            schema_name=filters.str("schema_name"),
        )
    )


@router.put("/dict/columns/{column_id}", summary="审核/修改字段")
def update_dict_column(column_id: int, request_body: ColumnUpdate):
    return api_success(
        dict_service.update_column(
            column_id,
            business_name=request_body.business_name,
            review_status=request_body.review_status,
            is_enum=request_body.is_enum,
            accept_ai_suggest=bool(request_body.accept_ai_suggest),
            clear_business_name=bool(request_body.clear_business_name),
            code_type=request_body.code_type,
        )
    )


@router.post("/dict/columns/batch-review", summary="批量审核字段")
def batch_review_columns(request_body: BatchReview):
    return api_success(
        dict_service.batch_review_columns(
            request_body.ids,
            request_body.review_status,
            accept_ai_suggest=request_body.accept_ai_suggest,
        )
    )


@router.post("/dict/refresh", summary="刷新知识库缓存（外部 SQL 修改 code_type 后调用）")
def refresh_dict():
    """数据迁移脚本直接 UPDATE t_column_dict.code_type 后，调本接口让内存缓存立即生效。"""
    from app.services.schema_context import schema_context

    schema_context.refresh()
    snapshots = schema_context.list_kb_snapshots()
    return api_success(
        {
            "refreshed": True,
            "knowledgeBases": [
                {
                    "dsId": snap.ds_id,
                    "displayName": snap.display_name,
                    "tables": len(snap.tables),
                    "codeTypes": len(snap.code_dict),
                }
                for snap in snapshots
            ],
        }
    )


@router.post("/dict/ai-suggest", summary="AI 生成字段中文名草案")
def ai_suggest(request: AiSuggestRequest):
    return api_success(dict_service.ai_suggest(request.table_names))


# ---------- 枚举 ----------
@router.get("/enums", summary="枚举列表（自动适配字段枚举/代码字典）")
def list_enums(request: Request):
    filters = QueryFilters(
        request,
        {
            "table_name": ("tableName", "table_name"),
            "column_name": ("columnName", "column_name"),
            "ds_id": ("dsId", "ds_id"),
            "keyword": ("keyword",),
            "code_type": ("codeType", "code_type"),
        },
    )
    return api_success(
        enum_service.list_enums(
            filters.str("table_name"),
            filters.str("column_name"),
            ensure_ds_id(filters.int("ds_id")),
            filters.str("keyword"),
            filters.str("code_type"),
        )
    )


@router.get("/enums/field-codes", summary="字段 → 代码类型/值列表（枚举页联动）")
def get_field_codes(request: Request):
    filters = QueryFilters(
        request,
        {
            "ds_id": ("dsId", "ds_id"),
            "table_name": ("tableName", "table_name"),
            "column_name": ("columnName", "column_name"),
        },
    )
    table_name = filters.str("table_name")
    column_name = filters.str("column_name")
    if not table_name or not column_name:
        raise BizError("tableName 和 columnName 不能为空")
    return api_success(
        enum_service.get_field_codes(
            ensure_ds_id(filters.int("ds_id")), table_name, column_name
        )
    )


@router.get("/codes", summary="代码字典（中央代码表）分页查询")
def list_codes(request: Request):
    filters = QueryFilters(
        request,
        {
            "ds_id": ("dsId", "ds_id"),
            "code_type": ("codeType", "code_type"),
            "keyword": ("keyword",),
            "page": ("page",),
            "size": ("size",),
        },
    )
    return api_success(
        enum_service.list_codes(
            ensure_ds_id(filters.int("ds_id")),
            filters.str("code_type"),
            filters.str("keyword"),
            filters.int("page", 1) or 1,
            filters.int("size", 50) or 50,
        )
    )


@router.put("/codes/{code_id}", summary="修改代码字典（只允许改名称/状态/上级）")
def update_code(code_id: int, request: CodeUpdate):
    return api_success(
        enum_service.update_code(
            code_id,
            code_name=request.code_name,
            review_status=request.review_status,
            parent_value=request.parent_value,
            code_type=request.code_type,
            code_value=request.code_value,
        )
    )


@router.post("/codes", summary="新增代码字典（人工维护）")
def create_code(request: CodeCreate):
    return api_success(
        enum_service.create_code(
            ensure_ds_id(request.ds_id),
            request.code_type,
            request.code_value,
            request.code_name,
            request.parent_value,
        )
    )


@router.post("/enums/sample", summary="采样枚举取值")
def sample_enum(request: EnumSampleRequest):
    return api_success(enum_service.sample_enum(request.table_name, request.column_name))


@router.post("/enums/ai-label", summary="AI 标注枚举含义")
def ai_label_enum(request: EnumAiLabelRequest):
    return api_success(enum_service.ai_label(request.table_name, request.column_name))


@router.put("/enums/{enum_id}", summary="修改枚举含义/审核状态")
def update_enum(enum_id: int, request: EnumUpdate):
    return api_success(
        enum_service.update_enum(enum_id, request.enum_label, request.review_status)
    )


@router.post("/enums/batch-review", summary="批量确认枚举")
def batch_review_enums(request: BatchReview):
    return api_success(enum_service.batch_review_enums(request.ids, request.review_status))


# ---------- 口径字典 ----------
def _ensure_ds_exists(db, ds_id: int) -> None:
    """校验 ds_id：0=全局（不校验）；其它值必须是真实存在的数据源。"""
    if ds_id == 0:
        return
    from app.models import Datasource

    row = db.get(Datasource, ds_id)
    if row is None:
        raise BizError(f"知识库 {ds_id} 不存在")


def _glossary_to_dict(row: Glossary) -> dict:
    return {
        "id": row.id,
        "term": row.term,
        "dsId": row.ds_id,
        "scope": "GLOBAL" if row.ds_id == 0 else "KB",
        "synonyms": row.synonyms,
        "definition": row.definition,
        "sqlHint": row.sql_hint,
        "relatedTables": row.related_tables,
        "enabled": bool(row.enabled),
        "createdAt": format_dt(row.created_at),
        "updatedAt": format_dt(row.updated_at),
    }


@router.get("/glossary", summary="口径字典列表")
def list_glossary(request: Request):
    filters = QueryFilters(
        request,
        {
            "page": ("page",),
            "size": ("size",),
            "keyword": ("keyword",),
            "ds_id": ("dsId", "ds_id"),
            "scope": ("scope",),
        },
    )
    page = max(filters.int("page", 1) or 1, 1)
    size = min(max(filters.int("size", 20) or 20, 1), 100)
    keyword = filters.str("keyword")
    ds_filter = filters.int("ds_id")
    scope = (filters.str("scope") or "all").lower()
    if scope not in ("all", "global", "ds"):
        raise BizError("scope 只能是 all / global / ds")
    with PlatformSession() as db:
        stmt = select(Glossary)
        if keyword:
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(
                    Glossary.term.like(like),
                    Glossary.synonyms.like(like),
                    Glossary.definition.like(like),
                )
            )
        if scope == "global":
            stmt = stmt.where(Glossary.ds_id == 0)
        elif scope == "ds":
            stmt = stmt.where(Glossary.ds_id > 0)
            if ds_filter is not None:
                stmt = stmt.where(Glossary.ds_id == ds_filter)
        elif ds_filter is not None:
            stmt = stmt.where(Glossary.ds_id == ds_filter)
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = db.scalars(
            stmt.order_by(Glossary.id).offset((page - 1) * size).limit(size)
        ).all()
        items = [_glossary_to_dict(row) for row in rows]
    return api_success({"list": items, "total": int(total), "page": page, "size": size})


@router.post("/glossary", summary="新增口径")
def create_glossary(request: GlossaryCreate):
    term = (request.term or "").strip()
    definition = (request.definition or "").strip()
    if not term or not definition:
        raise BizError("术语和定义都不能为空")
    with PlatformSession() as db:
        _ensure_ds_exists(db, request.ds_id)
        exists = db.scalars(
            select(Glossary).where(
                Glossary.term == term, Glossary.ds_id == request.ds_id
            )
        ).first()
        if exists is not None:
            scope_text = "全局" if request.ds_id == 0 else f"知识库 {request.ds_id}"
            raise BizError(f"{scope_text}下术语「{term}」已存在")
        row = Glossary(
            term=term,
            synonyms=request.synonyms,
            definition=definition,
            sql_hint=request.sql_hint,
            related_tables=request.related_tables,
            enabled=1 if request.enabled else 0,
            ds_id=request.ds_id,
        )
        db.add(row)
        db.commit()
        return api_success(_glossary_to_dict(row))


@router.put("/glossary/{glossary_id}", summary="修改口径")
def update_glossary(glossary_id: int, request: GlossaryUpdate):
    with PlatformSession() as db:
        row = db.get(Glossary, glossary_id)
        if row is None:
            raise BizError("口径不存在")
        if request.term is not None:
            if not request.term.strip():
                raise BizError("术语不能为空")
            row.term = request.term.strip()
        if request.synonyms is not None:
            row.synonyms = request.synonyms
        if request.definition is not None:
            if not request.definition.strip():
                raise BizError("定义不能为空")
            row.definition = request.definition.strip()
        if request.sql_hint is not None:
            row.sql_hint = request.sql_hint
        if request.related_tables is not None:
            row.related_tables = request.related_tables
        if request.enabled is not None:
            row.enabled = 1 if request.enabled else 0
        if request.ds_id is not None:
            _ensure_ds_exists(db, request.ds_id)
            row.ds_id = request.ds_id
        # 改术语或作用域后要重新校验 (term, ds_id) 唯一
        duplicate = db.scalars(
            select(Glossary).where(
                Glossary.term == row.term,
                Glossary.ds_id == row.ds_id,
                Glossary.id != row.id,
            )
        ).first()
        if duplicate is not None:
            raise BizError(f"该作用域下术语「{row.term}」已存在")
        db.commit()
        return api_success(_glossary_to_dict(row))


@router.delete("/glossary/{glossary_id}", summary="删除口径")
def delete_glossary(glossary_id: int):
    with PlatformSession() as db:
        row = db.get(Glossary, glossary_id)
        if row is None:
            raise BizError("口径不存在")
        db.delete(row)
        db.commit()
    return api_success(None)
