"""管理端：范例库 CRUD / 批量导入 / AI 生成问题描述（docs/04 §5.5）。"""

from fastapi import APIRouter, Depends, Request
from pydantic import Field

from app.api.query_utils import QueryFilters, ensure_ds_id
from app.core.response import api_success
from app.core.schemas import CamelModel
from app.core.security import require_admin
from app.services import example_admin

router = APIRouter(prefix="/admin", tags=["管理端-范例库"], dependencies=[Depends(require_admin)])


class ExampleCreate(CamelModel):
    question: str = ""
    sql_text: str = ""
    domain: str | None = None
    verified: bool = False
    # 归属知识库；不传=默认库；不存在→400
    ds_id: int | None = None


class ExampleUpdate(CamelModel):
    question: str | None = None
    domain: str | None = None
    enabled: bool | None = None
    verified: bool | None = None
    # 允许跨库移动：改后该范例只对目标库生效
    ds_id: int | None = None


class ExampleImportRequest(CamelModel):
    sql_texts: list[str] = Field(default_factory=list)
    ds_id: int | None = None


class ExampleAiDescribeRequest(CamelModel):
    ids: list[int] | None = None
    # 只给该库的范例生成描述；不传=不限库
    ds_id: int | None = None


class SyncPoolRequest(CamelModel):
    ds_id: int | None = None
    # 默认 dry-run，不写库；确认后传 apply=true 才真正重算池状态
    apply: bool = False


@router.get("/examples", summary="范例列表")
def list_examples(request: Request):
    filters = QueryFilters(
        request,
        {
            "page": ("page",),
            "size": ("size",),
            "keyword": ("keyword",),
            "domain": ("domain",),
            "enabled": ("enabled",),
            "ds_id": ("dsId", "ds_id"),
        },
    )
    enabled: bool | None = None
    if filters.str("enabled") is not None:
        enabled = filters.bool("enabled")
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(
        example_admin.list_examples(
            filters.int("page", 1) or 1,
            filters.int("size", 20) or 20,
            filters.str("keyword"),
            filters.str("domain"),
            enabled,
            ds_id,
        )
    )


@router.post("/examples", summary="新增范例")
def create_example(request: ExampleCreate):
    ds_id = ensure_ds_id(request.ds_id)
    # M29-B：SELECT * 会被 service 抛 BizError；返回 data 内含
    # poolAddedTables / noColumnTables / missingTables（additive）
    return api_success(
        example_admin.create_example(
            question=request.question,
            sql_text=request.sql_text,
            domain=request.domain,
            verified=request.verified,
            ds_id=ds_id,
        )
    )


@router.post("/examples/import", summary="批量导入 SQL")
def import_examples(request: ExampleImportRequest):
    ds_id = ensure_ds_id(request.ds_id)
    # M29-B：data 改为对象 {items, rejected, missingTables, noColumnTables, poolAddedTables}；
    # SELECT * 条目逐条跳过（不整批失败），导入默认 enabled=0、不自动入池。
    # items 元素结构与旧版 data 数组元素一致（{id, dsId, sqlText}）。
    return api_success(example_admin.import_examples(request.sql_texts, ds_id=ds_id))


@router.post("/examples/sync-table-pool", summary="按启用范例重算表池（默认 dry-run）")
def sync_table_pool(request: SyncPoolRequest):
    return api_success(
        example_admin.sync_table_pool(ensure_ds_id(request.ds_id), apply=request.apply)
    )


@router.post("/examples/ai-describe", summary="AI 生成问题描述")
def ai_describe_examples(request: ExampleAiDescribeRequest):
    ds_id = ensure_ds_id(request.ds_id) if request.ds_id is not None else None
    return api_success(example_admin.ai_describe(request.ids, ds_id=ds_id))


@router.put("/examples/{example_id}", summary="修改范例（可跨库移动）")
def update_example(example_id: int, request: ExampleUpdate):
    ds_id = ensure_ds_id(request.ds_id) if request.ds_id is not None else None
    return api_success(
        example_admin.update_example(
            example_id,
            question=request.question,
            domain=request.domain,
            enabled=request.enabled,
            verified=request.verified,
            ds_id=ds_id,
        )
    )


@router.delete("/examples/{example_id}", summary="删除范例")
def delete_example(example_id: int):
    example_admin.delete_example(example_id)
    return api_success(None)
