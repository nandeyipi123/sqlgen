"""字段字典服务（M3）：查询、审核、AI 补中文名，以及前台只读字典查询。

审核动作完成后会调用 schema_context.refresh()，让下一次提问立即用上新字典。
"""

import logging

from sqlalchemy import func, or_, select

from app.core.db import PlatformSession
from app.core.errors import BizError
from app.models import CodeDict, ColumnDict, ColumnEnum, Datasource, TableDict
from app.services.llm_client import llm_client
from app.services.llm_json import parse_json_object
from app.services.prompt_builder import load_template
from app.services.schema_context import schema_context
from app.services.schema_utils import bare_table_name, parse_required_filter_cols

logger = logging.getLogger(__name__)


# ---------- 序列化 ----------
def _fmt(dt) -> str | None:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


def _table_to_dict(row: TableDict, column_count: int, pending_count: int) -> dict:
    return {
        "id": row.id,
        "dsId": row.ds_id,
        "schemaName": row.schema_name or "",
        "tableName": row.table_name,
        "rawTableName": bare_table_name(row.table_name),
        "businessName": row.business_name,
        "tableComment": row.table_comment,
        "requiredFilterCols": row.required_filter_cols,
        "columnCount": column_count,
        "pendingCount": pending_count,
        "isCommon": bool(row.is_common),
        "poolStatus": row.pool_status,
        "source": row.source,
        "syncAt": _fmt(row.sync_at),
    }


def _column_to_dict(row: ColumnDict) -> dict:
    return {
        "id": row.id,
        "dsId": row.ds_id,
        "tableName": row.table_name,
        "columnName": row.column_name,
        "dataType": row.data_type,
        "columnComment": row.column_comment,
        "businessName": row.business_name,
        "aiSuggest": row.ai_suggest,
        "reviewStatus": row.review_status,
        "isEnum": bool(row.is_enum),
        "codeType": row.code_type,
        "codeTypeSource": row.code_type_source,
        "source": row.source,
        "isGenerated": bool(row.is_generated),
        "isDeprecated": bool(row.is_deprecated),
        "syncAt": _fmt(row.sync_at),
    }


def _enriched_column(row: ColumnDict) -> dict:
    """列表/回读用：带"统一解析后的 code_type/枚举数量/待映射警告"。"""
    item = _column_to_dict(row)
    resolved = None
    try:
        snapshot = schema_context.get_snapshot(row.ds_id)
        if snapshot is not None:
            for table in snapshot.tables:
                if table.table_name.lower() != row.table_name.lower():
                    continue
                for column in table.columns:
                    if column.column_name.lower() == row.column_name.lower():
                        resolved = column
                        break
                break
    except Exception:  # noqa: BLE001 - 列表不应因解析失败而崩
        resolved = None
    effective_code_type = resolved.code_type if resolved else row.code_type
    item.update(
        {
            "codeTypeResolved": effective_code_type,
            "codeTypeResolvedBy": resolved.resolved_by if resolved else None,
            "enumValueCount": len(resolved.pairs) if resolved else 0,
            # 黄色警告数据：标了枚举，但最终映射不到代码表（不注入枚举）
            "needsCodeTypeMapping": bool(row.is_enum == 1 and not effective_code_type),
            "mappingHint": resolved.hint if resolved else None,
        }
    )
    return item


# ---------- 表字典 ----------
def list_schemas(ds_id: int) -> list[str]:
    """返回某知识库下全部非空 schema_name（默认库 db_schema 排第一，其余按字母序）。"""
    with PlatformSession() as db:
        ds = db.get(Datasource, ds_id)
        default_schema = (ds.db_schema or "").strip() if ds is not None else ""
        rows = db.scalars(
            select(TableDict.schema_name)
            .where(TableDict.ds_id == ds_id, TableDict.schema_name != "")
            .distinct()
        ).all()
    schemas = {(name or "").strip() for name in rows if (name or "").strip()}
    return sorted(
        schemas,
        key=lambda s: (0 if default_schema and s.lower() == default_schema.lower() else 1, s.lower()),
    )


def list_tables(
    page: int = 1,
    size: int = 20,
    keyword: str | None = None,
    review_status: int | None = None,
    ds_id: int | None = None,
    schema_name: str | None = None,
) -> dict:
    """表列表：带字段数、待审字段数；ds_id 为空表示所有知识库。"""
    page = max(page, 1)
    # 多 Schema 场景表数可能超过 500，上限放宽至 1000
    size = min(max(size, 1), 1000)
    with PlatformSession() as db:
        stmt = select(TableDict)
        if ds_id is not None:
            stmt = stmt.where(TableDict.ds_id == ds_id)
        if schema_name:
            stmt = stmt.where(TableDict.schema_name == schema_name.strip())
        if keyword:
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(TableDict.table_name.like(like), TableDict.business_name.like(like))
            )
        if review_status is not None:
            sub = select(ColumnDict.table_name).where(ColumnDict.review_status == review_status)
            if ds_id is not None:
                sub = sub.where(ColumnDict.ds_id == ds_id)
            stmt = stmt.where(TableDict.table_name.in_(sub))
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = db.scalars(
            stmt.order_by(TableDict.is_common.desc(), TableDict.id)
            .offset((page - 1) * size)
            .limit(size)
        ).all()

        names = [row.table_name for row in rows]
        counts: dict[str, int] = {}
        pending: dict[str, int] = {}
        if names:
            count_stmt = select(ColumnDict.table_name, func.count(ColumnDict.id)).where(
                ColumnDict.table_name.in_(names)
            )
            pending_stmt = select(ColumnDict.table_name, func.count(ColumnDict.id)).where(
                ColumnDict.table_name.in_(names), ColumnDict.review_status == 0
            )
            if ds_id is not None:
                count_stmt = count_stmt.where(ColumnDict.ds_id == ds_id)
                pending_stmt = pending_stmt.where(ColumnDict.ds_id == ds_id)
            counts = dict(
                db.execute(count_stmt.group_by(ColumnDict.table_name)).all()
            )
            pending = dict(
                db.execute(pending_stmt.group_by(ColumnDict.table_name)).all()
            )
        items = [
            _table_to_dict(row, int(counts.get(row.table_name, 0)), int(pending.get(row.table_name, 0)))
            for row in rows
        ]
    return {"list": items, "total": int(total), "page": page, "size": size}


def update_table(
    table_id: int,
    business_name: str | None = None,
    is_common: bool | None = None,
    pool_status: int | None = None,
    required_filter_cols: str | None = None,
) -> dict:
    """修改表的中文名 / 常用标记 / 表池状态 / 大表必填过滤字段。"""
    with PlatformSession() as db:
        row = db.get(TableDict, table_id)
        if row is None:
            raise BizError("表不存在")
        if business_name is not None:
            row.business_name = business_name.strip() or None
        if is_common is not None:
            row.is_common = 1 if is_common else 0
        if pool_status is not None:
            if pool_status not in (0, 1, 2):
                raise BizError("表池状态只能是 0未纳入 / 1核心表 / 2关注")
            row.pool_status = pool_status
        if required_filter_cols is not None:
            parsed = parse_required_filter_cols(required_filter_cols)
            row.required_filter_cols = ",".join(parsed) if parsed else None
        db.commit()
        counts = db.execute(
            select(func.count(ColumnDict.id)).where(
                ColumnDict.table_name == row.table_name, ColumnDict.ds_id == row.ds_id
            )
        ).scalar_one()
        pending = db.execute(
            select(func.count(ColumnDict.id)).where(
                ColumnDict.table_name == row.table_name,
                ColumnDict.ds_id == row.ds_id,
                ColumnDict.review_status == 0,
            )
        ).scalar_one()
        result = _table_to_dict(row, int(counts), int(pending))
    schema_context.refresh()
    return result


# ---------- 字段字典 ----------
def list_columns(
    table_name: str | None = None,
    review_status: int | None = None,
    page: int = 1,
    size: int = 100,
    ds_id: int | None = None,
    schema_name: str | None = None,
) -> dict:
    """字段列表（含 AI 建议）；ds_id 指定知识库，避免未来同名表串库。"""
    page = max(page, 1)
    size = min(max(size, 1), 500)
    with PlatformSession() as db:
        stmt = select(ColumnDict)
        if ds_id is not None:
            stmt = stmt.where(ColumnDict.ds_id == ds_id)
        if schema_name:
            schema_tables = select(TableDict.table_name).where(
                TableDict.schema_name == schema_name.strip()
            )
            if ds_id is not None:
                schema_tables = schema_tables.where(TableDict.ds_id == ds_id)
            stmt = stmt.where(ColumnDict.table_name.in_(schema_tables))
        if table_name:
            stmt = stmt.where(ColumnDict.table_name == table_name)
        if review_status is not None:
            stmt = stmt.where(ColumnDict.review_status == review_status)
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = db.scalars(
            stmt.order_by(ColumnDict.table_name, ColumnDict.id)
            .offset((page - 1) * size)
            .limit(size)
        ).all()
        items = [_enriched_column(row) for row in rows]
    return {"list": items, "total": int(total), "page": page, "size": size}


def update_column(
    column_id: int,
    business_name: str | None = None,
    review_status: int | None = None,
    is_enum: bool | None = None,
    accept_ai_suggest: bool = False,
    clear_business_name: bool = False,
    code_type: str | None = None,
) -> dict:
    """审核/修改一个字段（部分更新 + 防御性归一化）。

    重要约定（防数据丢失）：
    - business_name 传 None 或空白 → **视为不更新**（前端整行回传 null 不会清空中文名）；
      真要清空必须显式传 clearBusinessName=true
    - review_status 只改状态，绝不因为改状态而清空中文名
    - 审核通过时若还没有中文名：显式 acceptAiSuggest=true 才用 AI 草案，否则拒绝
      （避免"点一下通过就把名字写没了/写错"）
    - code_type：不传=不更新；""=清空映射；非空=手工设置（source=MANUAL，需存在于代码字典）
    """
    if review_status is not None and review_status not in (0, 1, 2, 3):
        raise BizError("reviewStatus 只能是 0/1/2/3")
    with PlatformSession() as db:
        row = db.get(ColumnDict, column_id)
        if row is None:
            raise BizError("字段不存在")

        # 中文名：只接受"显式且非空"的更新；清空必须显式声明
        if clear_business_name:
            row.business_name = None
        elif business_name is not None and business_name.strip():
            row.business_name = business_name.strip()

        if review_status is not None:
            row.review_status = review_status
        if is_enum is not None:
            row.is_enum = 1 if is_enum else 0

        # 字段→代码类型映射：""=清空；非空=手工设置（MANUAL），必须存在于该库代码字典
        if code_type is not None:
            text = code_type.strip()
            if text:
                exists = db.scalars(
                    select(CodeDict).where(
                        CodeDict.ds_id == row.ds_id, CodeDict.code_type == text
                    ).limit(1)
                ).first()
                if exists is None:
                    raise BizError(
                        f"代码类型 {text} 在知识库 {row.ds_id} 的代码字典中不存在"
                    )
                row.code_type = text
                row.code_type_source = "MANUAL"
            else:
                row.code_type = None
                row.code_type_source = None

        # 审核通过但还没有中文名：只在显式 acceptAiSuggest 时采用 AI 草案
        if row.review_status == 1 and not row.business_name:
            if accept_ai_suggest and row.ai_suggest:
                row.business_name = row.ai_suggest
            elif row.ai_suggest:
                raise BizError(
                    "该字段还没有中文名：请填写中文名，或勾选【采用 AI 建议】（acceptAiSuggest=true）"
                )
            else:
                raise BizError("该字段还没有中文名：请先填写中文名，或先运行【AI 生成草案】")

        db.commit()
    # 先刷新内存快照，再组装返回值，保证 codeTypeResolved/needsCodeTypeMapping 与最新数据一致
    schema_context.refresh()
    with PlatformSession() as db:
        row = db.get(ColumnDict, column_id)
        result = _enriched_column(row) if row is not None else {}
    logger.info(
        "修改字段 column_id=%s：businessName=%r reviewStatus=%r isEnum=%r codeType=%r acceptAiSuggest=%s clearBusinessName=%s",
        column_id,
        business_name,
        review_status,
        is_enum,
        code_type,
        accept_ai_suggest,
        clear_business_name,
    )
    return result


def batch_review_columns(
    ids: list[int],
    review_status: int,
    accept_ai_suggest: bool = False,
) -> dict:
    """批量通过/拒绝。

    - 只改 review_status，**不隐式**写 business_name
    - 通过且字段还没有中文名时：只有显式 acceptAiSuggest=true 才把 ai_suggest 复制到 business_name，
      否则跳过该字段（skipped），避免把没有名字的字段"通过"成空
    - 拒绝/待审（0/2/3）永远不动中文名
    """
    if review_status not in (0, 1, 2, 3):
        raise BizError("reviewStatus 只能是 0/1/2/3")
    if not ids:
        raise BizError("请选择要审核的字段")
    updated = 0
    skipped = 0
    accepted_ai = 0
    with PlatformSession() as db:
        rows = db.scalars(select(ColumnDict).where(ColumnDict.id.in_(ids))).all()
        for row in rows:
            if review_status == 1 and not row.business_name:
                if accept_ai_suggest and row.ai_suggest:
                    row.business_name = row.ai_suggest
                    accepted_ai += 1
                else:
                    skipped += 1
                    continue
            row.review_status = review_status
            updated += 1
        db.commit()
    schema_context.refresh()
    result = {"updated": updated, "skipped": skipped, "acceptedAiSuggest": accepted_ai}
    logger.info(
        "批量审核字段：ids=%s...（共 %s 个），reviewStatus=%s，acceptAiSuggest=%s → 影响 %s 行，跳过 %s 行，采用 AI 建议 %s 个",
        ids[:10],
        len(ids),
        review_status,
        accept_ai_suggest,
        updated,
        skipped,
        accepted_ai,
    )
    return result


# ---------- AI 补中文名 ----------
def ai_suggest(table_names: list[str] | None = None) -> dict:
    """按表调用 COLUMN_NAMING 提示词，把建议写入 ai_suggest（不改审核状态）。"""
    with PlatformSession() as db:
        if table_names:
            tables = db.scalars(
                select(TableDict).where(TableDict.table_name.in_(table_names))
            ).all()
        else:
            # 默认只处理"还有待审字段"的表
            pending_tables = select(ColumnDict.table_name).where(ColumnDict.review_status == 0)
            tables = db.scalars(
                select(TableDict).where(TableDict.table_name.in_(pending_tables))
            ).all()

        table_infos = []
        for table in tables:
            columns = db.scalars(
                select(ColumnDict)
                .where(ColumnDict.table_name == table.table_name)
                .order_by(ColumnDict.id)
            ).all()
            if columns:
                table_infos.append((table.table_name, columns))

    if not table_infos:
        return {"tablesProcessed": 0, "fieldsUpdated": 0, "tokensUsed": 0, "failedTables": []}

    template = load_template("COLUMN_NAMING")
    tokens_used = 0
    updates: list[tuple[int, str]] = []
    failed: list[str] = []
    processed = 0

    for table_name, columns in table_infos:
        columns_text = "\n".join(
            f"{column.column_name} / {column.data_type or '未知类型'} / {column.column_comment or '无注释'}"
            for column in columns
        )
        content = template.replace("{tableName}", table_name).replace("{columns}", columns_text)
        messages = [
            {"role": "system", "content": content},
            {"role": "user", "content": "请输出 json。"},
        ]
        result = llm_client.chat(messages, json_mode=True, call_type="NAMING")
        tokens_used += result.total_tokens
        if not result.ok:
            logger.warning("表 %s AI 补中文名失败：%s", table_name, result.error)
            failed.append(table_name)
            continue

        data = parse_json_object(result.content)
        if not data or not isinstance(data.get("fields"), list):
            logger.warning("表 %s AI 返回格式不正确：%s", table_name, result.content[:200])
            failed.append(table_name)
            continue

        pending_names = {column.column_name for column in columns if column.review_status == 0}
        for item in data["fields"]:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            cn = str(item.get("cn") or "").strip()
            if not name or not cn or name not in pending_names:
                continue
            for column in columns:
                if column.column_name == name:
                    updates.append((column.id, cn))
                    break
        processed += 1

    if updates:
        with PlatformSession() as db:
            for column_id, cn in updates:
                row = db.get(ColumnDict, column_id)
                if row is not None and row.review_status == 0:
                    row.ai_suggest = cn
            db.commit()

    logger.info(
        "AI 补中文名完成：处理 %s 张表，写入 %s 个建议，tokens=%s，失败表=%s",
        processed,
        len(updates),
        tokens_used,
        failed,
    )
    return {
        "tablesProcessed": processed,
        "fieldsUpdated": len(updates),
        "tokensUsed": tokens_used,
        "failedTables": failed,
    }


# ---------- 前台只读字典 ----------
def public_tables(
    keyword: str | None = None,
    common_only: bool = False,
    ds_id: int | None = None,
    schema_name: str | None = None,
) -> dict:
    """前台查表列表（只查当前知识库）。"""
    with PlatformSession() as db:
        stmt = select(TableDict)
        if ds_id is not None:
            stmt = stmt.where(TableDict.ds_id == ds_id)
        if schema_name:
            stmt = stmt.where(TableDict.schema_name == schema_name.strip())
        if keyword:
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(TableDict.table_name.like(like), TableDict.business_name.like(like))
            )
        if common_only:
            stmt = stmt.where(TableDict.is_common == 1)
        rows = db.scalars(stmt.order_by(TableDict.is_common.desc(), TableDict.id)).all()
        count_stmt = select(ColumnDict.table_name, func.count(ColumnDict.id))
        if ds_id is not None:
            count_stmt = count_stmt.where(ColumnDict.ds_id == ds_id)
        counts = dict(db.execute(count_stmt.group_by(ColumnDict.table_name)).all())
        items = [
            {
                "dsId": row.ds_id,
                "schemaName": row.schema_name or "",
                "tableName": row.table_name,
                "rawTableName": bare_table_name(row.table_name),
                "displayName": row.business_name or row.table_name,
                "tableComment": row.table_comment,
                "requiredFilterCols": row.required_filter_cols,
                "columnCount": int(counts.get(row.table_name, 0)),
                "isCommon": bool(row.is_common),
            }
            for row in rows
        ]
    return {"list": items}


def public_table_columns(
    table_name: str, keyword: str | None = None, ds_id: int | None = None
) -> dict:
    """前台查某张表的字段（带枚举预览），只查当前知识库。"""
    with PlatformSession() as db:
        table_stmt = select(TableDict).where(TableDict.table_name == table_name)
        if ds_id is not None:
            table_stmt = table_stmt.where(TableDict.ds_id == ds_id)
        table = db.scalars(table_stmt).first()
        if table is None:
            # 报错里带上是哪个知识库查的：同名表可能属于另一个库，
            # 前端漏传 dsId 时会落回默认库，只写「表不存在」会让人以为是数据丢了。
            raise BizError(
                f"表 {table_name} 在知识库 {ds_id if ds_id is not None else '默认库'} 中不存在；"
                "若该表属于其它知识库，请传 dsId 参数"
            )
        stmt = select(ColumnDict).where(
            ColumnDict.table_name == table_name, ColumnDict.ds_id == table.ds_id
        )
        if keyword:
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(ColumnDict.column_name.like(like), ColumnDict.business_name.like(like))
            )
        columns = db.scalars(stmt.order_by(ColumnDict.id)).all()

        enum_rows = db.scalars(
            select(ColumnEnum).where(
                ColumnEnum.table_name == table_name,
                ColumnEnum.ds_id == table.ds_id,
                ColumnEnum.review_status == 1,
            )
        ).all()
        enum_map: dict[str, list[str]] = {}
        for row in enum_rows:
            if row.enum_label:
                enum_map.setdefault(row.column_name, []).append(
                    f"{row.enum_value}={row.enum_label}"
                )

        items = []
        for column in columns:
            preview = "、".join(enum_map.get(column.column_name, [])[:10])
            items.append(
                {
                    "dsId": column.ds_id,
                    "columnName": column.column_name,
                    "displayName": column.business_name or "-",
                    "dataType": column.data_type,
                    "isEnum": bool(column.is_enum),
                    "enumPreview": preview or None,
                }
            )
    return {
        "dsId": table.ds_id,
        "tableName": table.table_name,
        "displayName": table.business_name or table.table_name,
        "columns": items,
    }


def public_search_columns(
    keyword: str | None = None,
    limit: int = 50,
    ds_id: int | None = None,
    schema_name: str | None = None,
) -> dict:
    """跨表搜字段（前台字段速查），只查当前知识库。"""
    limit = min(max(limit, 1), 200)
    with PlatformSession() as db:
        stmt = (
            select(ColumnDict, TableDict.business_name, TableDict.schema_name)
            .join(TableDict, TableDict.table_name == ColumnDict.table_name)
            .where(ColumnDict.ds_id == TableDict.ds_id)
            .order_by(ColumnDict.table_name, ColumnDict.id)
            .limit(limit)
        )
        if ds_id is not None:
            stmt = stmt.where(ColumnDict.ds_id == ds_id)
        if schema_name:
            stmt = stmt.where(TableDict.schema_name == schema_name.strip())
        if keyword:
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(ColumnDict.column_name.like(like), ColumnDict.business_name.like(like))
            )
        rows = db.execute(stmt).all()
        items = [
            {
                "dsId": column.ds_id,
                "schemaName": table_schema or "",
                "tableName": column.table_name,
                "rawTableName": bare_table_name(column.table_name),
                "tableDisplayName": table_display or column.table_name,
                "columnName": column.column_name,
                "columnDisplayName": column.business_name or "-",
                "dataType": column.data_type,
            }
            for column, table_display, table_schema in rows
        ]
    return {"list": items}


# ---------- 前台速查（M15）：枚举反查 / 字段枚举 / 类型汇总 / 组织速查 ----------
def _fields_using_code_types(db, ds_id: int) -> dict[str, list[dict]]:
    """codeType(小写) -> 使用它的字段列表（精确 + 驼峰推断，去重）。"""
    from app.services.enum_mapping import code_type_candidates

    rows = db.scalars(
        select(ColumnDict).where(
            ColumnDict.ds_id == ds_id, ColumnDict.review_status.in_((1, 3))
        )
    ).all()
    known_types = {
        value.lower()
        for value in db.scalars(
            select(CodeDict.code_type).where(
                CodeDict.ds_id == ds_id, CodeDict.review_status == 1
            )
        ).all()
    }
    mapping: dict[str, list[dict]] = {}

    def add(code_type: str, row: ColumnDict, matched_by: str) -> None:
        bucket = mapping.setdefault(code_type.lower(), [])
        if any(
            item["tableName"] == row.table_name and item["columnName"] == row.column_name
            for item in bucket
        ):
            return
        bucket.append(
            {
                "tableName": row.table_name,
                "columnName": row.column_name,
                "businessName": row.business_name,
                "matchedBy": matched_by,
            }
        )

    for row in rows:
        if row.code_type:
            add(row.code_type, row, "COLUMN_FIELD")
            continue
        for candidate in code_type_candidates(row.column_name):
            if candidate.lower() in known_types:
                add(candidate, row, "INFERRED")
                break
    return mapping


def public_search_enums(ds_id: int, keyword: str | None = None, limit: int = 50) -> dict:
    """前台枚举值反查：ds2 查代码字典，ds1 查字段采样枚举。"""
    limit = min(max(limit or 50, 1), 200)
    text = (keyword or "").strip()
    if not text:
        return {"list": [], "total": 0, "dsId": ds_id, "source": None}
    with PlatformSession() as db:
        code_count = int(
            db.execute(
                select(func.count(CodeDict.id)).where(
                    CodeDict.ds_id == ds_id, CodeDict.review_status == 1
                )
            ).scalar_one()
        )
        if code_count:
            like = f"%{text}%"
            rows = db.scalars(
                select(CodeDict)
                .where(
                    CodeDict.ds_id == ds_id,
                    CodeDict.review_status == 1,
                    or_(
                        CodeDict.code_value.like(like),
                        CodeDict.code_name.like(like),
                        CodeDict.code_type.like(like),
                    ),
                )
                .order_by(CodeDict.code_type, CodeDict.code_value)
                .limit(limit)
            ).all()
            fields_map = _fields_using_code_types(db, ds_id)
            items = [
                {
                    "codeType": row.code_type,
                    "codeValue": row.code_value,
                    "codeName": row.code_name,
                    "parentValue": row.parent_value,
                    "tableName": None,
                    "columnName": None,
                    "fields": fields_map.get(row.code_type.lower(), [])[:8],
                }
                for row in rows
            ]
            return {
                "list": items,
                "total": len(items),
                "dsId": ds_id,
                "source": "CODE_DICT",
            }

        like = f"%{text}%"
        rows = db.scalars(
            select(ColumnEnum)
            .where(
                ColumnEnum.ds_id == ds_id,
                ColumnEnum.review_status == 1,
                or_(ColumnEnum.enum_value.like(like), ColumnEnum.enum_label.like(like)),
            )
            .order_by(ColumnEnum.table_name, ColumnEnum.column_name, ColumnEnum.enum_value)
            .limit(limit)
        ).all()
        items = [
            {
                "codeType": None,
                "codeValue": row.enum_value,
                "codeName": row.enum_label or "",
                "parentValue": None,
                "tableName": row.table_name,
                "columnName": row.column_name,
                "fields": [
                    {
                        "tableName": row.table_name,
                        "columnName": row.column_name,
                        "businessName": None,
                        "matchedBy": "COLUMN_ENUM",
                    }
                ],
            }
            for row in rows
        ]
        return {
            "list": items,
            "total": len(items),
            "dsId": ds_id,
            "source": "COLUMN_ENUM",
        }


def public_field_enums(ds_id: int, table_name: str, column_name: str) -> dict:
    """字段 → 枚举值（复用 enum_service.get_field_codes），带上字段中文名/类型。"""
    from app.services import enum_service

    with PlatformSession() as db:
        column = db.scalars(
            select(ColumnDict).where(
                ColumnDict.ds_id == ds_id,
                ColumnDict.table_name == table_name,
                ColumnDict.column_name == column_name,
            )
        ).first()
        if column is None:
            raise BizError(f"字段 {table_name}.{column_name} 不在知识库 {ds_id} 中")
        business_name = column.business_name
        data_type = column.data_type

    resolved = enum_service.get_field_codes(ds_id, table_name, column_name)
    return {
        "dsId": ds_id,
        "tableName": table_name,
        "columnName": column_name,
        "businessName": business_name,
        "dataType": data_type,
        "codeType": resolved.get("codeType"),
        "codeTypeSource": resolved.get("codeTypeSource"),
        "resolvedBy": resolved.get("resolvedBy"),
        "hint": resolved.get("hint"),
        "values": [
            {"value": item["value"], "label": item["name"]} for item in resolved.get("list", [])
        ],
    }


def public_enum_types(ds_id: int) -> dict:
    """代码类型汇总（前台浏览）：valueCount / fieldCount / 前 3 个示例值。"""
    with PlatformSession() as db:
        rows = db.scalars(
            select(CodeDict)
            .where(CodeDict.ds_id == ds_id, CodeDict.review_status == 1)
            .order_by(CodeDict.code_type, CodeDict.code_value)
        ).all()
        if not rows:
            return {
                "list": [],
                "dsId": ds_id,
                "source": "COLUMN_ENUM",
                "hint": "该知识库使用字段采样枚举（t_column_enum），没有代码类型汇总；请用字段枚举查询",
            }
        fields_map = _fields_using_code_types(db, ds_id)
        grouped: dict[str, list[CodeDict]] = {}
        for row in rows:
            grouped.setdefault(row.code_type, []).append(row)
        items = [
            {
                "codeType": code_type,
                "valueCount": len(values),
                "fieldCount": len(fields_map.get(code_type.lower(), [])),
                "sampleValues": [
                    {"value": row.code_value, "label": row.code_name}
                    for row in values[:3]
                ],
            }
            for code_type, values in grouped.items()
        ]
    items.sort(key=lambda item: (-item["fieldCount"], item["codeType"]))
    return {"list": items, "dsId": ds_id, "source": "CODE_DICT"}


def public_orgs(
    ds_id: int,
    keyword: str | None = None,
    page: int = 1,
    size: int = 20,
) -> dict:
    """前台组织速查：只返回 enabled=1（管理端仍返回全部）。"""
    from app.models import OrgDict

    page = max(page, 1)
    size = min(max(size, 1), 200)
    with PlatformSession() as db:
        stmt = select(OrgDict).where(OrgDict.ds_id == ds_id, OrgDict.enabled == 1)
        if keyword:
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(
                    OrgDict.org_no.like(like),
                    OrgDict.org_name.like(like),
                    OrgDict.short_name.like(like),
                )
            )
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = db.scalars(
            stmt.order_by(OrgDict.level, OrgDict.org_no)
            .offset((page - 1) * size)
            .limit(size)
        ).all()
        items = [
            {
                "orgNo": row.org_no,
                "orgName": row.org_name,
                "shortName": row.short_name,
                "level": row.level,
                "parentNo": row.parent_no,
                "namePath": row.name_path,
            }
            for row in rows
        ]
    return {"list": items, "total": int(total), "page": page, "size": size}


def public_org_tree(ds_id: int, keyword: str | None = None) -> dict:
    """组织树（一次查询 + 内存组树，只含 enabled=1；支持 keyword 剪枝）。

    - 父不存在/父被禁用 → 作为 root
    - 同级按 level, org_no 排序
    - keyword：保留命中节点 + 全部祖先 + 命中节点的全部下级；命中节点 matched=true
    - 超过 5000 条截断并标 truncated（当前 315 条不会触发）
    """
    from app.models import OrgDict

    max_nodes = 5000
    with PlatformSession() as db:
        rows = db.scalars(
            select(OrgDict)
            .where(OrgDict.ds_id == ds_id, OrgDict.enabled == 1)
            .order_by(OrgDict.level, OrgDict.org_no)
        ).all()
    total = len(rows)
    truncated = total > max_nodes
    if truncated:
        rows = rows[:max_nodes]

    nodes: dict[str, dict] = {}
    for row in rows:
        nodes[row.org_no] = {
            "_org_no": row.org_no,
            "_level": row.level,
            "orgNo": row.org_no,
            "orgName": row.org_name,
            "shortName": row.short_name,
            "level": row.level,
            "parentNo": row.parent_no,
            "namePath": row.name_path,
            "matched": False,
            "childrenCount": 0,
            "children": [],
        }

    roots: list[dict] = []
    for row in rows:
        node = nodes[row.org_no]
        parent = nodes.get(row.parent_no) if row.parent_no else None
        if parent is not None and parent is not node:
            parent["children"].append(node)
        else:
            roots.append(node)

    def sort_nodes(items: list[dict]) -> None:
        items.sort(
            key=lambda node: (
                node["_level"] if node["_level"] is not None else 999,
                node["_org_no"],
            )
        )
        for node in items:
            sort_nodes(node["children"])

    sort_nodes(roots)

    matched = 0
    text = (keyword or "").strip().lower()
    if text:
        hits = [
            row.org_no
            for row in rows
            if text
            in f"{row.org_no or ''} {row.org_name or ''} {row.short_name or ''}".lower()
        ]
        matched = len(hits)
        keep: set[str] = set()

        def ancestors(org_no: str) -> None:
            seen: set[str] = set()
            current = nodes.get(org_no)
            while current is not None:
                parent_no = current.get("parentNo")
                if not parent_no or parent_no not in nodes or parent_no in seen:
                    return
                seen.add(parent_no)
                keep.add(parent_no)
                current = nodes.get(parent_no)

        def descendants(node: dict) -> None:
            for child in node["children"]:
                keep.add(child["orgNo"])
                descendants(child)

        for org_no in hits:
            keep.add(org_no)
            nodes[org_no]["matched"] = True
            ancestors(org_no)
            descendants(nodes[org_no])

        def prune(node: dict) -> None:
            node["children"] = [c for c in node["children"] if c["orgNo"] in keep]
            for child in node["children"]:
                prune(child)

        for root in roots:
            prune(root)
        roots = [root for root in roots if root["orgNo"] in keep]

    def finalize(node: dict) -> dict:
        node["childrenCount"] = len(node["children"])
        for child in node["children"]:
            finalize(child)
        node.pop("_org_no", None)
        node.pop("_level", None)
        return node

    for root in roots:
        finalize(root)
    return {
        "dsId": ds_id,
        "total": total,
        "matched": matched,
        "roots": roots,
        "truncated": truncated,
    }
