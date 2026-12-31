"""范例库管理（M3）：CRUD、批量导入、AI 生成问题描述。

检索打分仍由 example_service.search 负责，本文件只管管理端维护。

M29-B：
- 案例 SQL 硬拒绝 `SELECT *`（含 `t.*`；COUNT(*) 不算）——案例要建立列索引/裁剪表结构；
- 保存/启用案例时按 SQL 引用表自动入核心池（只加不减），并返回
  `poolAddedTables / noColumnTables / missingTables` 供前端提示改动。
"""

import logging
import re

import sqlglot
from sqlalchemy import func, or_, select
from sqlglot import exp

from app.core.db import PlatformSession
from app.core.errors import BizError
from app.models import ChatMessage, ChatSession, ColumnDict, Datasource, SqlExample, TableDict
from app.services.llm_client import llm_client
from app.services.llm_json import parse_json_object
from app.services.prompt_builder import load_template
from app.services.schema_context import schema_context
from app.services.schema_utils import resolve_table_name, split_table_name

logger = logging.getLogger(__name__)

# 允许的业务域（docs/03 §4.5）
VALID_DOMAINS = ("客户档案", "电费", "电量", "电费电量", "计量", "台区", "采集", "费控", "缴费", "其他")

# 案例 SQL 不允许 SELECT *（用户已确认）：否则无法建立列索引 / 按案例裁剪表结构
SELECT_STAR_MESSAGE = "案例 SQL 请写全字段，不要用 SELECT *，否则无法建立列索引和裁剪表结构"


def _fmt(dt) -> str | None:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


def _to_dict(row: SqlExample) -> dict:
    return {
        "id": row.id,
        "dsId": row.ds_id,
        "question": row.question,
        "sqlText": row.sql_text,
        "tablesUsed": row.tables_used,
        "domain": row.domain,
        "source": row.source,
        "verified": bool(row.verified),
        "enabled": bool(row.enabled),
        "usageCount": row.usage_count,
        "createdBy": row.created_by,
        "createdAt": _fmt(row.created_at),
        "updatedAt": _fmt(row.updated_at),
    }


def _validate_domain(domain: str | None) -> str | None:
    if domain is None or domain == "":
        return None
    if domain not in VALID_DOMAINS:
        raise BizError("业务域只能是：" + " / ".join(VALID_DOMAINS))
    return domain


def _has_select_star(sql: str) -> bool:
    """SQL 的 SELECT 投影里是否有 `*` 或 `t.*`（硬拒绝用）。

    - `SELECT * FROM t` → 投影是 `exp.Star`
    - `SELECT a.* FROM t a` → 投影是 `Column(this=Star)`
    - `SELECT COUNT(*) ...` → 投影是 `Count`，星号只是函数的参数，**不算**
    - 子查询/CTE 里的 SELECT 投影同样检查（同样会隐藏列结构）
    - 解析失败不拦截（交给后续 guard/试跑），避免误伤方言特殊的合法 SQL
    """
    text = (sql or "").strip()
    if not text:
        return False
    try:
        # 用 parse 而不是 parse_one：多语句时也能检查到后面语句里的 SELECT *
        statements = sqlglot.parse(text, dialect="mysql")
    except Exception:  # noqa: BLE001 - 解析失败不在这里拦截
        return False
    for tree in statements or []:
        if tree is None:
            continue
        for select in tree.find_all(exp.Select):
            for projection in select.expressions:
                if isinstance(projection, exp.Star):
                    return True
                # t.* 会被解析成 Column(this=Star, table=...)
                if isinstance(projection, exp.Column) and isinstance(projection.this, exp.Star):
                    return True
    return False


def _ensure_sql_no_select_star(sql: str) -> None:
    """案例 SQL 出现 SELECT * 直接拒绝（不保存）。"""
    if _has_select_star(sql):
        raise BizError(SELECT_STAR_MESSAGE)


def list_examples(
    page: int = 1,
    size: int = 20,
    keyword: str | None = None,
    domain: str | None = None,
    enabled: bool | None = None,
    ds_id: int | None = None,
) -> dict:
    """范例列表（按知识库过滤）。"""
    page = max(page, 1)
    size = min(max(size, 1), 100)
    with PlatformSession() as db:
        stmt = select(SqlExample)
        if ds_id is not None:
            stmt = stmt.where(SqlExample.ds_id == ds_id)
        if keyword:
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(or_(SqlExample.question.like(like), SqlExample.sql_text.like(like)))
        if domain:
            stmt = stmt.where(SqlExample.domain == domain)
        if enabled is not None:
            stmt = stmt.where(SqlExample.enabled == (1 if enabled else 0))
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = db.scalars(
            stmt.order_by(SqlExample.id.desc()).offset((page - 1) * size).limit(size)
        ).all()
        items = [_to_dict(row) for row in rows]
    return {"list": items, "total": int(total), "page": page, "size": size}


def create_example(
    question: str,
    sql_text: str,
    domain: str | None = None,
    verified: bool = False,
    ds_id: int | None = None,
) -> dict:
    """手工新增一条范例（归属指定知识库）。

    M29-B：SQL 有 SELECT * → BizError 不保存；保存成功（enabled=1）时按引用表自动入池，
    返回 data 内附加 `poolAddedTables / noColumnTables / missingTables`。
    """
    if ds_id is None:
        ds_id = schema_context.default_ds_id() or 1
    question = (question or "").strip()
    sql_text = (sql_text or "").strip()
    if not question:
        raise BizError("问题描述不能为空")
    if not sql_text:
        raise BizError("SQL 不能为空")
    _ensure_sql_no_select_star(sql_text)
    with PlatformSession() as db:
        row = SqlExample(
            ds_id=ds_id,
            question=question,
            sql_text=sql_text,
            domain=_validate_domain(domain),
            source="MANUAL",
            verified=1 if verified else 0,
            enabled=1,
        )
        db.add(row)
        # 新案例默认启用 → 引用表自动入核心池（只加不减）
        pool_info = _classify_example_tables(db, ds_id, [sql_text], apply=True)
        db.commit()
        result = {**_to_dict(row), **pool_info}
    _refresh_schema_after_pool_change(ds_id, pool_info)
    logger.info(
        "新增范例：id=%s，ds_id=%s，question=%r；自动入池=%s，无字段=%s，缺表=%s",
        result["id"],
        ds_id,
        question[:50],
        pool_info["poolAddedTables"],
        pool_info["noColumnTables"],
        pool_info["missingTables"],
    )
    return result


def update_example(
    example_id: int,
    question: str | None = None,
    domain: str | None = None,
    enabled: bool | None = None,
    verified: bool | None = None,
    ds_id: int | None = None,
) -> dict:
    """修改范例（问题描述 / 业务域 / 启停 / 是否验证 / 归属知识库）。

    ds_id 变更 = 跨库移动：该范例之后只对目标库生效（示例检索按 ds_id 过滤）。

    M29-B：把案例**启用**（enabled=true）或已启用状态下跨库移动时，按该案例 SQL 重算
    自动入池，返回 `poolAddedTables / noColumnTables / missingTables`；停用不动表池（只加不减）。
    """
    with PlatformSession() as db:
        row = db.get(SqlExample, example_id)
        if row is None:
            raise BizError("范例不存在")
        if question is not None:
            if not question.strip():
                raise BizError("问题描述不能为空")
            row.question = question.strip()
        if domain is not None:
            row.domain = _validate_domain(domain)
        if enabled is not None:
            row.enabled = 1 if enabled else 0
        if verified is not None:
            row.verified = 1 if verified else 0
        if ds_id is not None:
            row.ds_id = ds_id

        # 触发自动入池：显式启用；或已启用状态下跨库移动（用该案例 SQL 在新库重算）
        pool_info = _empty_pool_info()
        trigger_pool = bool(enabled) if enabled is not None else (
            ds_id is not None and row.enabled == 1
        )
        if trigger_pool and row.sql_text:
            pool_info = _classify_example_tables(db, row.ds_id, [row.sql_text], apply=True)
        db.commit()
        refresh_ds_id = row.ds_id
        result = {**_to_dict(row), **pool_info}
    if trigger_pool:
        _refresh_schema_after_pool_change(refresh_ds_id, pool_info)
        logger.info(
            "修改范例：id=%s，enabled=%s，ds_id=%s；自动入池=%s，无字段=%s，缺表=%s",
            example_id,
            result["enabled"],
            refresh_ds_id,
            pool_info["poolAddedTables"],
            pool_info["noColumnTables"],
            pool_info["missingTables"],
        )
    return result


def delete_example(example_id: int) -> None:
    """删除范例。"""
    with PlatformSession() as db:
        row = db.get(SqlExample, example_id)
        if row is None:
            raise BizError("范例不存在")
        db.delete(row)
        db.commit()


def import_examples(sql_texts: list[str], ds_id: int | None = None) -> dict:
    """批量导入存量 SQL（question 留空，等 AI 生成问题描述）；归属指定知识库。

    M29-B：
    - 逐条校验 `SELECT *`，被拒条目**跳过**并放进 `rejected: [{sqlText, reason}]`（不整批失败）；
    - 导入默认 `enabled=0`，**不自动入池**（等人工启用时再入），`poolAddedTables` 恒为 `[]`；
    - 仍返回引用表的 `missingTables / noColumnTables` 供前端提示。

    返回 `{items, rejected, missingTables, noColumnTables, poolAddedTables}`；
    items 元素结构与旧版 data 数组元素一致：`{id, dsId, sqlText}`。
    """
    if ds_id is None:
        ds_id = schema_context.default_ds_id() or 1
    cleaned = [sql.strip() for sql in (sql_texts or []) if sql and sql.strip()]
    if not cleaned:
        raise BizError("没有可导入的 SQL")

    imported: list[dict] = []
    rejected: list[dict] = []
    valid_sqls: list[str] = []
    for sql_text in cleaned:
        if _has_select_star(sql_text):
            rejected.append({"sqlText": sql_text, "reason": SELECT_STAR_MESSAGE})
            continue
        valid_sqls.append(sql_text)

    pool_info = _empty_pool_info()
    if valid_sqls:
        with PlatformSession() as db:
            for sql_text in valid_sqls:
                row = SqlExample(
                    ds_id=ds_id,
                    question="",
                    sql_text=sql_text,
                    source="IMPORT",
                    verified=0,
                    enabled=0,  # 导入后默认停用，等人工审核 question 再启用
                )
                db.add(row)
                db.flush()
                imported.append({"id": row.id, "dsId": ds_id, "sqlText": row.sql_text})
            # 导入不改池状态（apply=False）；缺表/无字段只用于提示
            pool_info = _classify_example_tables(db, ds_id, valid_sqls, apply=False)
            db.commit()

    if rejected:
        logger.warning(
            "批量导入：ds_id=%s，%s 条因 SELECT * 被拒绝：%s",
            ds_id,
            len(rejected),
            [item["sqlText"][:80] for item in rejected][:5],
        )
    logger.info(
        "批量导入范例：ds_id=%s，提交 %s 条，成功导入 %s 条，拒绝 %s 条，缺表 %s，无字段 %s，ids=%s",
        ds_id,
        len(sql_texts or []),
        len(imported),
        len(rejected),
        pool_info["missingTables"],
        pool_info["noColumnTables"],
        [item["id"] for item in imported][:10],
    )
    return {
        "items": imported,
        "rejected": rejected,
        "missingTables": pool_info["missingTables"],
        "noColumnTables": pool_info["noColumnTables"],
        "poolAddedTables": [],  # 导入默认停用，不自动入池
    }


def save_from_message(
    message_id: int,
    operator: str,
    question_override: str | None = None,
    domain: str | None = None,
) -> dict:
    """把一条助手消息存为范例（"越用越准"的闭环）。

    - 复用 t_sql_example，source='GENERATED'，verified=(execStatus=='OK')
    - question 默认取该会话里对应的 USER 问题原文，可覆盖
    - tables_used 从消息里取；domain 不传默认"其他"
    - **幂等**：同一 messageId 重复存（question+sql 相同）返回已存在的 exampleId
    """
    with PlatformSession() as db:
        message = db.get(ChatMessage, message_id)
        if message is None or message.operator_name != operator:
            raise BizError("消息不存在或无权操作")
        if message.role != "ASSISTANT":
            raise BizError("只能把助手生成的结果存为范例")
        if not message.sql_text:
            raise BizError("该消息没有可保存的 SQL")
        # M29-B：案例 SQL 不允许 SELECT *（无法建立列索引/裁剪表结构）
        _ensure_sql_no_select_star(message.sql_text)

        # 找这条助手消息对应的用户问题（同一会话、id 更小的最近一条 USER 消息）
        user_message = db.scalars(
            select(ChatMessage)
            .where(
                ChatMessage.session_id == message.session_id,
                ChatMessage.role == "USER",
                ChatMessage.id < message.id,
            )
            .order_by(ChatMessage.id.desc())
            .limit(1)
        ).first()

        default_question = (
            (message.question or "").strip()
            or (user_message.question if user_message else "")
            or ""
        ).strip()
        question = (question_override or "").strip() or default_question
        if not question:
            raise BizError("问题描述不能为空")

        domain_value = _validate_domain(domain) or "其他"
        tables = message.tables_used if isinstance(message.tables_used, list) else []
        tables_text = ",".join(str(item) for item in tables)[:512] or None
        verified = 1 if message.exec_status == "OK" else 0
        # 归属跟随消息所在会话的知识库（否则退回当前默认库）
        session = db.get(ChatSession, message.session_id) if message.session_id else None
        example_ds_id = session.ds_id if session is not None else (schema_context.default_ds_id() or 1)

        # 幂等：同一消息的 (ds, question, sql) 已存过就直接返回
        existing = db.scalars(
            select(SqlExample).where(
                SqlExample.source == "GENERATED",
                SqlExample.ds_id == example_ds_id,
                SqlExample.question == question,
                SqlExample.sql_text == message.sql_text,
            )
        ).first()
        if existing is not None:
            # 幂等返回；顺手补一次自动入池（只加不减，历史案例也能补齐池）
            pool_info = _classify_example_tables(
                db, example_ds_id, [message.sql_text], apply=True
            )
            db.commit()
            saved_id = existing.id
        else:
            row = SqlExample(
                ds_id=example_ds_id,
                question=question,
                sql_text=message.sql_text,
                tables_used=tables_text,
                domain=domain_value,
                source="GENERATED",
                verified=verified,
                enabled=1,
                created_by=operator,
            )
            db.add(row)
            # M29-B：存为范例后默认启用 → 引用表自动入核心池
            pool_info = _classify_example_tables(
                db, example_ds_id, [message.sql_text], apply=True
            )
            db.commit()
            saved_id = row.id
            logger.info(
                "消息 %s 存为范例：exampleId=%s，question=%r，verified=%s，tables=%r；"
                "自动入池=%s，无字段=%s，缺表=%s",
                message_id,
                row.id,
                question[:50],
                bool(verified),
                tables_text,
                pool_info["poolAddedTables"],
                pool_info["noColumnTables"],
                pool_info["missingTables"],
            )

    _refresh_schema_after_pool_change(example_ds_id, pool_info)
    return {"exampleId": saved_id, **pool_info}


def ai_describe(ids: list[int] | None = None, ds_id: int | None = None) -> dict:
    """给导入的 SQL 批量生成 question/domain。

    ds_id 不为空时只处理该库的范例（避免给别的库生成描述），其余计入 skipped。
    """
    with PlatformSession() as db:
        stmt = select(SqlExample)
        if ids:
            stmt = stmt.where(SqlExample.id.in_(ids))
        else:
            # 默认补全"还没有问题描述"的
            stmt = stmt.where(SqlExample.question == "")
        if ds_id is not None:
            stmt = stmt.where(SqlExample.ds_id == ds_id)
        targets = db.scalars(stmt.order_by(SqlExample.id)).all()
        target_infos = [(row.id, row.sql_text) for row in targets]
        skipped = len(ids or []) - len(target_infos) if ids else 0

    if not target_infos:
        return {"updated": 0, "tokensUsed": 0, "failed": 0, "skipped": skipped, "dsId": ds_id}

    template = load_template("EXAMPLE_DESCRIBE")
    tokens_used = 0
    updated = 0
    failed = 0

    for example_id, sql_text in target_infos:
        content = template.replace("{sql}", sql_text)
        messages = [
            {"role": "system", "content": content},
            {"role": "user", "content": "请输出 json。"},
        ]
        result = llm_client.chat(messages, json_mode=True, call_type="EXAMPLE_DESCRIBE")
        tokens_used += result.total_tokens
        if not result.ok:
            failed += 1
            logger.warning("范例 %s 生成问题描述失败：%s", example_id, result.error)
            continue
        data = parse_json_object(result.content)
        if not data:
            failed += 1
            continue
        question = str(data.get("question") or "").strip()
        domain = str(data.get("domain") or "").strip()
        if not question:
            failed += 1
            continue
        if domain not in VALID_DOMAINS:
            domain = "其他"
        with PlatformSession() as db:
            row = db.get(SqlExample, example_id)
            if row is not None:
                row.question = question
                row.domain = domain
                db.commit()
                updated += 1

    logger.info(
        "范例 AI 描述完成：ds_id=%s，更新 %s 条，失败 %s 条，跳过 %s 条，tokens=%s",
        ds_id,
        updated,
        failed,
        skipped,
        tokens_used,
    )
    return {
        "updated": updated,
        "tokensUsed": tokens_used,
        "failed": failed,
        "skipped": skipped,
        "dsId": ds_id,
    }


# ---------- 表引用 / 缺表提示 / 同步表池（M19） ----------
def _extract_tables(sql: str) -> set[str]:
    """从一条 SQL 里取引用表（小写去重，带库名前缀时保留 `schema.table`）；解析失败降级正则。"""
    text = (sql or "").strip()
    if not text:
        return set()
    try:
        tree = sqlglot.parse_one(text, dialect="mysql")
        cte_names = {
            cte.alias.lower()
            for cte in tree.find_all(exp.CTE)
            if getattr(cte, "alias", None)
        }
        tables: set[str] = set()
        for table in tree.find_all(exp.Table):
            name = (table.name or "").strip()
            if not name:
                continue
            if not table.db and name.lower() in cte_names:
                continue
            db = (table.db or "").strip()
            tables.add(f"{db}.{name}".lower() if db else name.lower())
        if tables:
            return tables
    except Exception:  # noqa: BLE001 - 解析失败走正则兜底
        pass
    fallback: set[str] = set()
    for match in re.finditer(r"(?is)\b(?:from|join)\s+([`\w\.]+)", text):
        schema, bare = split_table_name(match.group(1))
        if not bare:
            continue
        fallback.add(f"{schema}.{bare}".lower() if schema else bare.lower())
    return fallback


def _default_schema_for(db, ds_id: int) -> str:
    """查数据源默认 schema（Datasource.db_schema），不存在返回空串。"""
    ds = db.get(Datasource, ds_id)
    return (ds.db_schema or "").strip() if ds is not None else ""


def _resolve_referenced_tables(
    referenced: set[str],
    known_lower,
    default_schema: str = "",
) -> tuple[set[str], list[str]]:
    """把 SQL 提取的表名解析到当前 ds 字典里的规范小写表名，返回 (已匹配集合, 缺失列表)。"""
    known_map = {str(key).lower(): str(key).lower() for key in known_lower}
    matched: set[str] = set()
    missing: set[str] = set()
    for name in referenced:
        resolved = resolve_table_name(name, known_map, default_schema)
        if resolved is not None:
            matched.add(resolved)
        else:
            missing.add(name)
    return matched, sorted(missing)


def _empty_pool_info() -> dict:
    """自动入池三分类的空结果（形状稳定，前端可直接读）。"""
    return {"poolAddedTables": [], "noColumnTables": [], "missingTables": []}


def _classify_example_tables(
    db,
    ds_id: int,
    sql_texts: list[str],
    apply: bool = False,
) -> dict:
    """把 SQL 引用表分成三类：自动入池 / 字典有但无字段 / 字典里没有。

    - 字典里有且 `pool_status=1` → 不动（不返回）
    - 字典里有但 `pool_status=0/2` 且有字段 → `apply=True` 时置 1，记入 `poolAddedTables`
    - 字典里有但 0 字段 → `noColumnTables`（无法自动纳入，需先同步/导入字段字典）
    - 字典里没有 → `missingTables`

    **只加不减**：停用/删除案例不会把表移出池；整体收敛仍由 `sync_table_pool` 负责。
    `apply=False` 时只统计、不写库（批量导入用，导入默认停用不入池）。
    """
    result = _empty_pool_info()
    referenced: set[str] = set()
    for sql in sql_texts or []:
        referenced |= _extract_tables(sql)
    if not referenced:
        return result

    rows = db.scalars(select(TableDict).where(TableDict.ds_id == ds_id)).all()
    known = {row.table_name.lower(): row for row in rows}
    default_schema = _default_schema_for(db, ds_id)
    matched, missing = _resolve_referenced_tables(referenced, known.keys(), default_schema)
    candidates = sorted(matched)

    # 引用表的字段数（表名大小写不敏感；以 t_column_dict 实际行数为准）
    column_counts: dict[str, int] = {}
    if candidates:
        count_rows = db.execute(
            select(func.lower(ColumnDict.table_name), func.count(ColumnDict.id))
            .where(
                ColumnDict.ds_id == ds_id,
                func.lower(ColumnDict.table_name).in_(candidates),
            )
            .group_by(func.lower(ColumnDict.table_name))
        ).all()
        column_counts = {name: int(count) for name, count in count_rows}

    for name in candidates:
        row = known[name]
        if row.pool_status == 1:
            continue  # 已在核心池，不动
        if column_counts.get(name, 0) <= 0:
            result["noColumnTables"].append(name)
            continue
        if apply:
            row.pool_status = 1
            result["poolAddedTables"].append(name)
        # apply=False（批量导入）：池外有字段的表不入池也不报，前端提示"启用时会自动入池"
    result["missingTables"] = missing
    return result


def _refresh_schema_after_pool_change(ds_id: int, pool_info: dict) -> None:
    """有表被自动入池 / 有缺表时刷新一次 schema 缓存（无变化不刷，避免白开销）。"""
    if pool_info.get("poolAddedTables") or pool_info.get("missingTables"):
        schema_context.refresh(ds_id)


def missing_tables(ds_id: int, sql_texts: list[str]) -> list[str]:
    """当前 ds 字典里不存在、但 SQL 引用了的表（排序去重，不阻断保存）。"""
    referenced: set[str] = set()
    for sql in sql_texts or []:
        referenced |= _extract_tables(sql)
    if not referenced:
        return []
    with PlatformSession() as db:
        known = {
            name.lower()
            for name in db.scalars(
                select(TableDict.table_name).where(TableDict.ds_id == ds_id)
            ).all()
        }
        default_schema = _default_schema_for(db, ds_id)
    _matched, missing = _resolve_referenced_tables(referenced, known, default_schema)
    return missing


def sync_table_pool(ds_id: int, apply: bool = False) -> dict:
    """按当前启用范例重算表池（dry-run 默认不写库）。

    - 被范例引用且在字典里 → pool_status=1
    - 未被引用 → 0（pool=2 也按规则归 0/1，不做特殊保留）
    - 引用但字典不存在 → missingTables（需先导入 DDL）
    """
    with PlatformSession() as db:
        sqls = db.scalars(
            select(SqlExample.sql_text).where(
                SqlExample.ds_id == ds_id, SqlExample.enabled == 1
            )
        ).all()
        referenced: set[str] = set()
        for sql in sqls:
            referenced |= _extract_tables(sql)
        rows = db.scalars(select(TableDict).where(TableDict.ds_id == ds_id)).all()
        known = {row.table_name.lower(): row for row in rows}
        default_schema = _default_schema_for(db, ds_id)
        matched, missing = _resolve_referenced_tables(
            referenced, known.keys(), default_schema
        )
        pool_in = sorted(matched)
        pool_out = sorted(
            name
            for name, row in known.items()
            if row.pool_status == 1 and name not in matched
        )
        before_pool = sum(1 for row in rows if row.pool_status == 1)
        before = {"pool": before_pool, "totalTables": len(rows)}

        if apply:
            for name, row in known.items():
                row.pool_status = 1 if name in matched else 0
            db.commit()
            after_pool = sum(1 for row in rows if row.pool_status == 1)
            after = {"pool": after_pool, "totalTables": len(rows)}
        else:
            after = None

    if apply:
        schema_context.refresh(ds_id)
        logger.info(
            "同步表池：ds_id=%s，引用 %s 张，入池 %s，出池 %s，缺表 %s，pool %s→%s",
            ds_id,
            len(referenced),
            len(pool_in),
            len(pool_out),
            len(missing),
            before_pool,
            after["pool"] if after else before_pool,
        )

    result = {
        "applied": bool(apply),
        "dsId": ds_id,
        "referenced": sorted(referenced),
        "poolIn": pool_in,
        "poolOut": pool_out,
        "missingTables": missing,
        "before": before,
    }
    if after is not None:
        result["after"] = after
    return result
