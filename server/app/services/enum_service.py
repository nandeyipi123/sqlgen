"""枚举字典服务（M3）：采样、AI 标注、人工审核。

采样从业务只读库取真实取值分布；AI 标注只写建议（review_status 保持 0）。
"""

import logging
import re

from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError

from app.core.db import PlatformSession
from app.core.errors import BizError
from app.models import CodeDict, ColumnDict, ColumnEnum, TableDict
from app.services import datasource_service
from app.services.llm_client import llm_client
from app.services.llm_json import parse_json_object
from app.services.prompt_builder import load_template

logger = logging.getLogger(__name__)

# 单表行数超过这个数就不采样（防止把大表拖慢）
MAX_SAMPLE_ROWS = 5_000_000
SAMPLE_LIMIT = 30

# 表名/字段名白名单：只允许字母数字下划线，防 SQL 注入
_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")


def _fmt(dt) -> str | None:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


def _enum_to_dict(row: ColumnEnum) -> dict:
    return {
        "id": row.id,
        "dsId": row.ds_id,
        "tableName": row.table_name,
        "columnName": row.column_name,
        "enumValue": row.enum_value,
        "enumLabel": row.enum_label,
        "labelSource": row.label_source,
        "reviewStatus": row.review_status,
        "rowCount": row.row_count,
        "createdAt": _fmt(row.created_at),
    }


def _validate_names(table_name: str, column_name: str) -> None:
    """校验表名字段名：只允许字母数字下划线，且必须在字段字典里。"""
    if not _NAME_RE.match(table_name or "") or not _NAME_RE.match(column_name or ""):
        raise BizError("表名/字段名不合法")
    with PlatformSession() as db:
        exists = db.scalars(
            select(ColumnDict).where(
                ColumnDict.table_name == table_name, ColumnDict.column_name == column_name
            )
        ).first()
    if exists is None:
        raise BizError("该字段不在字段字典里，请先同步字典")


def _code_to_enum_dict(row: CodeDict) -> dict:
    """把 t_code_dict 的一行映射成"枚举页可展示"的形状（与 t_column_enum 兼容）。"""
    return {
        "id": row.id,
        "dsId": row.ds_id,
        "source": "CODE_DICT",
        "tableName": None,
        "columnName": None,
        "codeType": row.code_type,
        "codeValue": row.code_value,
        "codeName": row.code_name,
        "enumValue": row.code_value,
        "enumLabel": row.code_name,
        "parentValue": row.parent_value,
        "labelSource": "CODE_DICT",
        "reviewStatus": row.review_status,
        "rowCount": None,
        "createdAt": _fmt(row.sync_at),
    }


def code_to_dict(row: CodeDict) -> dict:
    """代码字典行的统一接口形状（与 GET /admin/codes 列表项一致）。"""
    return {
        "id": row.id,
        "dsId": row.ds_id,
        "codeType": row.code_type,
        "codeValue": row.code_value,
        "codeName": row.code_name,
        "parentValue": row.parent_value,
        "source": row.source,
        "reviewStatus": row.review_status,
        "syncAt": _fmt(row.sync_at),
    }


def create_code(
    ds_id: int,
    code_type: str,
    code_value: str,
    code_name: str,
    parent_value: str | None = None,
) -> dict:
    """新增一条代码字典（人工维护，source=MANUAL）。

    注意：code_value/code_type 是业务数据的关联键，创建后不允许改。
    """
    code_type = (code_type or "").strip()
    code_value = (code_value or "").strip()
    code_name = (code_name or "").strip()
    if not code_type or not code_value or not code_name:
        raise BizError("codeType / codeValue / codeName 都不能为空")
    with PlatformSession() as db:
        exists = db.scalars(
            select(CodeDict).where(
                CodeDict.ds_id == ds_id,
                CodeDict.code_type == code_type,
                CodeDict.code_value == code_value,
            )
        ).first()
        if exists is not None:
            raise BizError(f"代码类型 {code_type} 下代码值 {code_value} 已存在")
        row = CodeDict(
            ds_id=ds_id,
            code_type=code_type,
            code_value=code_value,
            code_name=code_name,
            parent_value=(parent_value or "").strip() or None,
            source="MANUAL",
            review_status=1,
        )
        db.add(row)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise BizError(f"代码类型 {code_type} 下代码值 {code_value} 已存在") from exc
        result = code_to_dict(row)
    logger.info(
        "新增代码字典：ds_id=%s，codeType=%s，codeValue=%s，codeName=%r",
        ds_id,
        code_type,
        code_value,
        code_name,
    )
    return result


def update_code(
    code_id: int,
    code_name: str | None = None,
    review_status: int | None = None,
    parent_value: str | None = None,
    code_type: str | None = None,
    code_value: str | None = None,
) -> dict:
    """人工维护代码字典：只允许改 code_name / review_status / parent_value。"""
    if code_type is not None or code_value is not None:
        raise BizError(
            "不允许修改 code_type / code_value：业务数据按代码值关联，改了会错位；如需纠正请新增一条并停用旧值"
        )
    if review_status is not None and review_status not in (0, 1):
        raise BizError("reviewStatus 只能是 0 或 1")
    with PlatformSession() as db:
        row = db.get(CodeDict, code_id)
        if row is None:
            raise BizError("代码字典记录不存在")
        if code_name is not None:
            text_name = code_name.strip()
            if not text_name:
                raise BizError("codeName 不能为空")
            row.code_name = text_name
        if review_status is not None:
            row.review_status = review_status
        if parent_value is not None:
            row.parent_value = parent_value.strip() or None
        row.source = "MANUAL"
        db.commit()
        result = code_to_dict(row)
        log_info = (row.id, row.code_type, row.code_value, row.code_name)
    logger.info(
        "修改代码字典：id=%s，codeType=%s，codeValue=%s，新 codeName=%r",
        log_info[0],
        log_info[1],
        log_info[2],
        log_info[3],
    )
    return result


def list_codes(
    ds_id: int,
    code_type: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    size: int = 50,
) -> dict:
    """代码字典（中央代码表）分页列表，供"枚举/代码表"页面使用。"""
    page = max(page, 1)
    size = min(max(size, 1), 500)
    with PlatformSession() as db:
        stmt = select(CodeDict).where(CodeDict.ds_id == ds_id)
        if code_type:
            stmt = stmt.where(CodeDict.code_type == code_type)
        if keyword:
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(
                    CodeDict.code_type.like(like),
                    CodeDict.code_value.like(like),
                    CodeDict.code_name.like(like),
                )
            )
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = db.scalars(
            stmt.order_by(CodeDict.code_type, CodeDict.code_value)
            .offset((page - 1) * size)
            .limit(size)
        ).all()
        type_rows = db.execute(
            select(CodeDict.code_type, func.count(CodeDict.id))
            .where(CodeDict.ds_id == ds_id)
            .group_by(CodeDict.code_type)
            .order_by(CodeDict.code_type)
        ).all()
        items = [
            {
                "id": row.id,
                "dsId": row.ds_id,
                "codeType": row.code_type,
                "codeValue": row.code_value,
                "codeName": row.code_name,
                "parentValue": row.parent_value,
                "source": row.source,
                "reviewStatus": row.review_status,
                "syncAt": _fmt(row.sync_at),
            }
            for row in rows
        ]
        code_types = [{"codeType": name, "count": int(count)} for name, count in type_rows]
    return {
        "list": items,
        "total": int(total),
        "page": page,
        "size": size,
        "dsId": ds_id,
        "codeTypes": code_types,
    }


def get_field_codes(ds_id: int, table_name: str, column_name: str) -> dict:
    """字段 → 代码类型/值列表（前端枚举页"左字段→右值"联动）。

    与 schema_context 注入枚举**共用** `enum_mapping.resolve_column_codes`，
    优先级：t_column_dict.code_type → 驼峰推断 → t_column_enum → null+hint。
    每次实时读库，所以人工 UPDATE code_type 后立即生效。
    """
    from app.services.enum_mapping import code_type_candidates, resolve_column_codes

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

        wanted_types = {c.lower() for c in code_type_candidates(column_name)}
        if column.code_type:
            wanted_types.add(column.code_type.lower())
        code_rows = db.scalars(
            select(CodeDict).where(
                CodeDict.ds_id == ds_id,
                CodeDict.review_status == 1,
                func.lower(CodeDict.code_type).in_(wanted_types),
            )
        ).all()
        code_dict: dict[str, dict[str, str]] = {}
        for row in code_rows:
            code_dict.setdefault(row.code_type.lower(), {})[row.code_value] = row.code_name

        enum_rows = db.scalars(
            select(ColumnEnum)
            .where(
                ColumnEnum.ds_id == ds_id,
                ColumnEnum.table_name == table_name,
                ColumnEnum.column_name == column_name,
                ColumnEnum.review_status == 1,
            )
            .order_by(ColumnEnum.enum_value)
        ).all()
        field_enums = [
            (row.enum_value, row.enum_label or "") for row in enum_rows if row.enum_label
        ]

        resolution = resolve_column_codes(
            column_name,
            column.code_type,
            column.code_type_source,
            code_dict,
            field_enums,
        )

    return {
        "dsId": ds_id,
        "tableName": table_name,
        "columnName": column_name,
        "codeType": resolution.code_type,
        "codeTypeSource": resolution.code_type_source,
        "source": resolution.value_source,
        "list": [{"value": value, "name": name} for value, name in resolution.pairs],
        "total": len(resolution.pairs),
        "resolvedBy": resolution.resolved_by,
        "hint": resolution.hint,
    }


def list_enums(
    table_name: str | None = None,
    column_name: str | None = None,
    ds_id: int | None = None,
    keyword: str | None = None,
    code_type: str | None = None,
) -> dict:
    """枚举列表（按知识库）。

    两套枚举机制并存（docs/17 §3.3）：
    - 有 t_column_enum 的库（demo）：返回字段采样枚举；
    - 只有 t_code_dict 的库（epmp）：**自动切换为代码字典**，返回兼容形状（source=CODE_DICT）。
    """
    with PlatformSession() as db:
        stmt = select(ColumnEnum)
        if ds_id is not None:
            stmt = stmt.where(ColumnEnum.ds_id == ds_id)
        if table_name:
            stmt = stmt.where(ColumnEnum.table_name == table_name)
        if column_name:
            stmt = stmt.where(ColumnEnum.column_name == column_name)
        rows = db.scalars(
            stmt.order_by(ColumnEnum.table_name, ColumnEnum.column_name, ColumnEnum.id)
        ).all()
        if rows:
            items = [_enum_to_dict(row) for row in rows]
            return {"list": items, "total": len(items), "dsId": ds_id, "source": "COLUMN_ENUM"}

        # 没有字段枚举 → 看该库是否有代码字典（epmp 就是这种）
        code_stmt = select(CodeDict)
        if ds_id is not None:
            code_stmt = code_stmt.where(CodeDict.ds_id == ds_id)
        if code_type:
            code_stmt = code_stmt.where(CodeDict.code_type == code_type)
        if keyword:
            like = f"%{keyword.strip()}%"
            code_stmt = code_stmt.where(
                or_(
                    CodeDict.code_type.like(like),
                    CodeDict.code_value.like(like),
                    CodeDict.code_name.like(like),
                )
            )
        code_rows = db.scalars(
            code_stmt.order_by(CodeDict.code_type, CodeDict.code_value)
        ).all()
        items = [_code_to_enum_dict(row) for row in code_rows]
    return {
        "list": items,
        "total": len(items),
        "dsId": ds_id,
        "source": "CODE_DICT",
        "hint": "该库的枚举主数据在代码字典（t_code_dict），已自动切换展示；可用 /api/admin/codes 按 codeType 分页查询",
    }


def sample_enum(table_name: str, column_name: str) -> dict:
    """从业务库采样某个字段的取值分布，写入 t_column_enum。"""
    _validate_names(table_name, column_name)
    datasource, engine = datasource_service.get_default_engine()
    try:
        with engine.connect() as connection:
            total_rows = int(
                connection.execute(text(f"SELECT COUNT(*) FROM `{table_name}`")).scalar_one()
            )
            if total_rows > MAX_SAMPLE_ROWS:
                return {
                    "sampled": 0,
                    "skipped": True,
                    "reason": f"表行数 {total_rows} 超过 {MAX_SAMPLE_ROWS}，已跳过采样，请手工维护枚举",
                }
            rows = connection.execute(
                text(
                    f"SELECT `{column_name}` AS value, COUNT(*) AS cnt FROM `{table_name}` "
                    f"GROUP BY `{column_name}` ORDER BY cnt DESC LIMIT {SAMPLE_LIMIT}"
                )
            ).mappings().all()
    except Exception as exc:  # noqa: BLE001
        logger.warning("枚举采样失败：%s", exc)
        return {"sampled": 0, "skipped": True, "reason": f"采样失败：{exc}"}
    finally:
        engine.dispose()

    values = [
        ("" if row["value"] is None else str(row["value"]), int(row["cnt"]))
        for row in rows
        if row["value"] is not None
    ]
    if not values:
        return {"sampled": 0, "skipped": True, "reason": "该字段没有任何非空取值"}

    with PlatformSession() as db:
        existing = {
            row.enum_value: row
            for row in db.scalars(
                select(ColumnEnum).where(
                    ColumnEnum.ds_id == datasource.id,
                    ColumnEnum.table_name == table_name,
                    ColumnEnum.column_name == column_name,
                )
            ).all()
        }
        for value, count in values:
            row = existing.get(value)
            if row is not None:
                # 保留已有中文含义与审核状态，只更新行数
                row.row_count = count
            else:
                db.add(
                    ColumnEnum(
                        ds_id=datasource.id,
                        table_name=table_name,
                        column_name=column_name,
                        enum_value=value,
                        label_source="AUTO",
                        review_status=0,
                        row_count=count,
                    )
                )
        db.commit()

    logger.info("枚举采样完成：%s.%s，%s 个取值", table_name, column_name, len(values))
    return {"sampled": len(values), "skipped": False, "reason": None}


# AI 标注里不允许出现的占位词（出现就按"留空"处理）
_FORBIDDEN_LABELS = ("未知", "其他", "待确认", "不确定", "其他值", "unknown", "other")


def _reference_labels(current_table: str, current_column: str) -> str:
    """给 AI 看其它字段已审核的标注风格（最多 8 组）。"""
    with PlatformSession() as db:
        rows = db.scalars(
            select(ColumnEnum)
            .where(ColumnEnum.review_status == 1, ColumnEnum.enum_label.is_not(None))
            .order_by(ColumnEnum.table_name, ColumnEnum.column_name, ColumnEnum.id)
        ).all()

    grouped: dict[tuple[str, str], list[str]] = {}
    for row in rows:
        key = (row.table_name, row.column_name)
        if key == (current_table, current_column):
            continue
        grouped.setdefault(key, []).append(f"{row.enum_value}={row.enum_label}")

    lines = []
    for (table, column), pairs in list(grouped.items())[:8]:
        lines.append(f"- {table}.{column}：" + "、".join(pairs[:6]))
    return "\n".join(lines) if lines else "（暂无参考标注）"


def _is_placeholder_label(label: str) -> bool:
    """判断模型是否在敷衍（用"未知/其他"之类占位词）。"""
    lowered = label.lower()
    return any(word in lowered for word in _FORBIDDEN_LABELS)


def ai_label(table_name: str, column_name: str) -> dict:
    """用 AI 推测枚举值的中文含义，写入 enum_label（review_status 保持 0）。

    改进点（M4）：
    - 提示词里补：表中文名、字段中文名、同库其它枚举的标注风格参考
    - 拿不准要求 label 留空 + confidence=low；模型输出"未知/其他"等占位词按留空处理
    """
    _validate_names(table_name, column_name)
    with PlatformSession() as db:
        rows = db.scalars(
            select(ColumnEnum)
            .where(ColumnEnum.table_name == table_name, ColumnEnum.column_name == column_name)
            .order_by(ColumnEnum.row_count.desc(), ColumnEnum.id)
        ).all()
        column_info = db.scalars(
            select(ColumnDict).where(
                ColumnDict.table_name == table_name, ColumnDict.column_name == column_name
            )
        ).first()
        table_info = db.scalars(
            select(TableDict).where(TableDict.table_name == table_name)
        ).first()
        column_cn = (column_info.business_name if column_info else None) or column_name
        table_cn = (table_info.business_name if table_info else None) or table_name
        enum_rows = list(rows)

    if not enum_rows:
        raise BizError("该字段还没有采样枚举值，请先采样")

    values_text = "\n".join(
        f"{row.enum_value}（{row.row_count or 0} 行）" for row in enum_rows
    )
    reference_text = _reference_labels(table_name, column_name)

    template = load_template("ENUM_LABELING")
    content = (
        template.replace("{tableName}", table_name)
        .replace("{tableCn}", table_cn)
        .replace("{columnName}", column_name)
        .replace("{columnCn}", column_cn)
        .replace("{values}", values_text)
        .replace("{referenceLabels}", reference_text)
    )
    messages = [
        {"role": "system", "content": content},
        {"role": "user", "content": "请输出 json。"},
    ]
    result = llm_client.chat(messages, json_mode=True, call_type="ENUM_LABELING")
    if not result.ok:
        raise BizError(f"AI 标注失败：{result.error}")

    data = parse_json_object(result.content)
    labels = data.get("labels") if data else None
    if not isinstance(labels, list):
        raise BizError("AI 返回格式不正确，请重试")

    label_map: dict[str, str] = {}
    placeholder_values: list[str] = []
    for item in labels:
        if not isinstance(item, dict):
            continue
        value = str(item.get("value") or "").strip()
        label = str(item.get("label") or "").strip()
        if not value:
            continue
        if not label or _is_placeholder_label(label):
            # 拿不准 / 占位词：不写入，留给人工
            placeholder_values.append(value)
            continue
        label_map[value] = label

    updated = 0
    with PlatformSession() as db:
        for row in db.scalars(
            select(ColumnEnum).where(
                ColumnEnum.table_name == table_name, ColumnEnum.column_name == column_name
            )
        ).all():
            label = label_map.get(row.enum_value)
            if label:
                row.enum_label = label
                row.label_source = "LLM"
                updated += 1
        db.commit()

    logger.info(
        "枚举 AI 标注完成：%s.%s，写入 %s 个，留空 %s 个，tokens=%s",
        table_name,
        column_name,
        updated,
        len(placeholder_values),
        result.total_tokens,
    )
    return {
        "updated": updated,
        "blank": len(placeholder_values),
        "blankValues": placeholder_values,
        "tokensUsed": result.total_tokens,
    }


def update_enum(
    enum_id: int,
    enum_label: str | None = None,
    review_status: int | None = None,
) -> dict:
    """人工修改枚举含义 / 审核状态。"""
    if review_status is not None and review_status not in (0, 1, 2, 3):
        raise BizError("reviewStatus 只能是 0/1/2/3")
    with PlatformSession() as db:
        row = db.get(ColumnEnum, enum_id)
        if row is None:
            raise BizError("枚举值不存在")
        if enum_label is not None:
            row.enum_label = enum_label.strip() or None
            row.label_source = "MANUAL"
        if review_status is not None:
            row.review_status = review_status
        db.commit()
        return _enum_to_dict(row)


def batch_review_enums(ids: list[int], review_status: int = 1) -> dict:
    """批量确认/拒绝枚举。"""
    if review_status not in (0, 1, 2, 3):
        raise BizError("reviewStatus 只能是 0/1/2/3")
    if not ids:
        raise BizError("请选择要审核的枚举值")
    with PlatformSession() as db:
        rows = db.scalars(select(ColumnEnum).where(ColumnEnum.id.in_(ids))).all()
        for row in rows:
            row.review_status = review_status
        db.commit()
        updated = len(rows)
    skipped = max(len(ids) - updated, 0)  # 不存在的 id 视为跳过
    logger.info(
        "批量审核枚举：ids=%s...（共 %s 个），reviewStatus=%s，影响 %s 行，跳过 %s 行",
        ids[:10],
        len(ids),
        review_status,
        updated,
        skipped,
    )
    return {"updated": updated, "skipped": skipped}
