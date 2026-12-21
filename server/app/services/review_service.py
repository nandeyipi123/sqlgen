"""SQL 问题审查服务：用户标记错误回答，管理员处理并沉淀范例库。

- 前台/问答日志提交标记（userNote 必填）
- 管理端按知识库列表 / 统计 / 处理 / 删除
- 处理时可填写修正 SQL，并一键写入 t_sql_example（复用范例库规则）
"""

import json
import logging
from datetime import datetime

from sqlalchemy import func, or_, select

from app.core.db import PlatformSession
from app.core.errors import BizError
from app.core.time_utils import format_dt
from app.models import ChatMessage, ChatSession, SqlExample, SqlReview
from app.services import example_admin
from app.services.schema_context import schema_context
from app.services.sql_format import pretty_sql

logger = logging.getLogger(__name__)

VALID_REVIEW_STATUSES = ("PENDING", "RESOLVED", "IGNORED")
VALID_ISSUE_TYPES = (
    "表选错/缺表",
    "字段不对/缺字段",
    "缺枚举值",
    "业务口径不对",
    "关联条件错",
    "SQL报错",
    "其他",
)
VALID_RESOLUTION_TYPES = (
    "补表/字段",
    "补枚举",
    "补口径",
    "加范例",
    "调Prompt/规则",
    "其他",
)


def _validate_issue_types(issue_types: list[str] | None) -> list[str]:
    """去重保序并校验问题类型标签。"""
    result: list[str] = []
    for raw in issue_types or []:
        item = raw.strip() if isinstance(raw, str) else raw
        if item not in VALID_ISSUE_TYPES:
            raise BizError(
                f"问题类型不合法：{raw}（可选：{' / '.join(VALID_ISSUE_TYPES)}）"
            )
        if item not in result:
            result.append(item)
    return result


def _validate_resolution_types(resolution_types: list[str] | None) -> list[str]:
    """去重保序并校验处理方式标签。"""
    result: list[str] = []
    for raw in resolution_types or []:
        item = raw.strip() if isinstance(raw, str) else raw
        if item not in VALID_RESOLUTION_TYPES:
            raise BizError(
                f"处理方式不合法：{raw}（可选：{' / '.join(VALID_RESOLUTION_TYPES)}）"
            )
        if item not in result:
            result.append(item)
    return result


def _to_dict(row: SqlReview) -> dict:
    """审查记录序列化（小驼峰，字段严格对齐前端契约）。"""
    return {
        "id": row.id,
        "dsId": row.ds_id,
        "sessionId": row.session_id,
        "messageId": row.message_id,
        "question": row.question,
        "generatedSql": row.generated_sql or "",
        "generatedSqlPretty": pretty_sql(row.generated_sql or ""),
        "tablesUsed": row.tables_used or [],
        "execStatus": row.exec_status,
        "execError": row.exec_error,
        "issueTypes": row.issue_types or [],
        "userNote": row.user_note,
        "reporterName": row.reporter_name,
        "status": row.status,
        "resolutionTypes": row.resolution_types or [],
        "resolutionNote": row.resolution_note,
        "correctedSql": row.corrected_sql,
        "exampleId": row.example_id,
        "resolvedBy": row.resolved_by,
        "resolvedAt": format_dt(row.resolved_at),
        "createdAt": format_dt(row.created_at),
        "updatedAt": format_dt(row.updated_at),
    }


def submit_review(
    message_id: int,
    user_note: str,
    issue_types: list[str] | None,
    reporter_name: str,
    require_owner: bool = True,
) -> dict:
    """提交/更新一条问题审查记录（同一消息幂等）。"""
    note = (user_note or "").strip()
    if not note:
        raise BizError("请填写具体错在哪里，不能留空")
    if len(note) > 2000:
        raise BizError("问题描述请控制在 2000 字以内")
    types = _validate_issue_types(issue_types)

    with PlatformSession() as db:
        message = db.get(ChatMessage, message_id)
        if message is None:
            raise BizError("消息不存在")
        if message.role != "ASSISTANT":
            raise BizError("只能标记助手回答")
        if require_owner and message.operator_name != reporter_name:
            raise BizError("消息不存在")

        session = db.get(ChatSession, message.session_id) if message.session_id else None
        ds_id = session.ds_id if session is not None else (schema_context.default_ds_id() or 1)

        question = (message.question or "").strip()
        if not question and message.session_id:
            prev_question = db.scalars(
                select(ChatMessage.question)
                .where(
                    ChatMessage.session_id == message.session_id,
                    ChatMessage.role == "USER",
                    ChatMessage.id < message.id,
                )
                .order_by(ChatMessage.id.desc())
                .limit(1)
            ).first()
            question = (prev_question or "").strip()
        if not question:
            question = "(无问题文本)"

        row = db.scalars(
            select(SqlReview).where(SqlReview.message_id == message_id)
        ).first()
        if row is None:
            row = SqlReview(
                ds_id=ds_id,
                session_id=message.session_id,
                message_id=message_id,
                question=question,
                generated_sql=message.sql_text,
                tables_used=message.tables_used,
                exec_status=message.exec_status,
                exec_error=message.exec_error,
                issue_types=types,
                user_note=note,
                reporter_name=reporter_name,
                status="PENDING",
            )
            db.add(row)
        else:
            row.user_note = note
            row.issue_types = types
            row.reporter_name = reporter_name
            if row.status != "PENDING":
                # 重新打开审查：保留历史 corrected_sql/example_id 方便对照
                row.status = "PENDING"
                row.resolved_at = None
        db.commit()
        db.refresh(row)
        return _to_dict(row)


def get_review_map_by_messages(message_ids: list[int]) -> dict[int, dict]:
    """批量取消息对应的审查状态，供会话消息与问答日志附加（避免 N+1）。"""
    ids = [int(item) for item in (message_ids or []) if item is not None]
    if not ids:
        return {}
    with PlatformSession() as db:
        rows = db.scalars(
            select(SqlReview).where(SqlReview.message_id.in_(ids))
        ).all()
        return {
            row.message_id: {
                "id": row.id,
                "status": row.status,
                "userNote": row.user_note,
                "issueTypes": row.issue_types or [],
            }
            for row in rows
        }


def get_summary(ds_id: int) -> dict:
    """按知识库统计各审查状态数量。"""
    result = {"pending": 0, "resolved": 0, "ignored": 0, "total": 0}
    with PlatformSession() as db:
        rows = db.execute(
            select(SqlReview.status, func.count(SqlReview.id))
            .where(SqlReview.ds_id == ds_id)
            .group_by(SqlReview.status)
        ).all()
    total = 0
    for status, count in rows:
        value = int(count)
        total += value
        if status == "PENDING":
            result["pending"] = value
        elif status == "RESOLVED":
            result["resolved"] = value
        elif status == "IGNORED":
            result["ignored"] = value
    result["total"] = total
    return result


def list_reviews(
    ds_id: int,
    status: str | None = None,
    issue_type: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    size: int = 20,
    message_id: int | None = None,
) -> dict:
    """管理端审查列表：按知识库 + 状态/问题类型/关键词筛选，并返回全量状态计数。"""
    page = max(page, 1)
    size = min(max(size, 1), 100)

    status_value = (status or "").strip()
    if status_value and status_value != "ALL":
        if status_value not in VALID_REVIEW_STATUSES:
            raise BizError("状态只能是：" + " / ".join(VALID_REVIEW_STATUSES))
    else:
        status_value = ""

    issue_type_value = (issue_type or "").strip()
    if issue_type_value and issue_type_value not in VALID_ISSUE_TYPES:
        raise BizError("问题类型不合法：" + " / ".join(VALID_ISSUE_TYPES))

    with PlatformSession() as db:
        counts = {"PENDING": 0, "RESOLVED": 0, "IGNORED": 0}
        count_rows = db.execute(
            select(SqlReview.status, func.count(SqlReview.id))
            .where(SqlReview.ds_id == ds_id)
            .group_by(SqlReview.status)
        ).all()
        for row_status, count in count_rows:
            if row_status in counts:
                counts[row_status] = int(count)

        stmt = select(SqlReview).where(SqlReview.ds_id == ds_id)
        if message_id is not None:
            stmt = stmt.where(SqlReview.message_id == message_id)
        if status_value:
            stmt = stmt.where(SqlReview.status == status_value)
        if issue_type_value:
            # JSON_CONTAINS(issue_types, '"缺枚举值"')，在 MySQL 8 稳定工作
            stmt = stmt.where(
                func.json_contains(
                    SqlReview.issue_types,
                    json.dumps(issue_type_value, ensure_ascii=False),
                )
            )
        if keyword and keyword.strip():
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(
                    SqlReview.question.like(like),
                    SqlReview.user_note.like(like),
                    SqlReview.generated_sql.like(like),
                    SqlReview.resolution_note.like(like),
                )
            )

        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = db.scalars(
            stmt.order_by(SqlReview.id.desc()).offset((page - 1) * size).limit(size)
        ).all()
        items = [_to_dict(row) for row in rows]

    return {
        "list": items,
        "total": int(total),
        "page": page,
        "size": size,
        "counts": counts,
    }


def update_review(
    review_id: int,
    *,
    status: str | None = None,
    resolution_types: list[str] | None = None,
    resolution_note: str | None = None,
    corrected_sql: str | None = None,
    save_to_example: bool = False,
    example_question: str | None = None,
    example_domain: str | None = None,
    operator: str = "管理员",
) -> dict:
    """管理端处理审查记录：更新状态/归因/备注/修正 SQL，可选沉淀范例。"""
    refresh_ds_id: int | None = None
    pool_info: dict | None = None
    example_result: dict | None = None

    with PlatformSession() as db:
        row = db.get(SqlReview, review_id)
        if row is None:
            raise BizError("审查记录不存在")

        if status is not None and status not in VALID_REVIEW_STATUSES:
            raise BizError("状态只能是：" + " / ".join(VALID_REVIEW_STATUSES))
        if resolution_types is not None:
            validated_resolution_types = _validate_resolution_types(resolution_types)
        else:
            validated_resolution_types = None
        domain_value = (
            example_admin._validate_domain(example_domain)
            if save_to_example and example_domain is not None
            else None
        )

        # ---------- 范例校验与写入（先校验，避免半截写入） ----------
        if save_to_example:
            final_sql = (
                corrected_sql.strip()
                if corrected_sql is not None
                else (row.corrected_sql or "").strip()
            )
            if not final_sql:
                raise BizError("勾选存入范例库时，请先填写修正后的正确 SQL")
            final_question = (example_question or "").strip() or (row.question or "").strip()
            if not final_question:
                raise BizError("范例问题描述不能为空")
            example_admin._ensure_sql_no_select_star(final_sql)

        # ---------- 基础字段更新 ----------
        if resolution_types is not None:
            row.resolution_types = validated_resolution_types
        if resolution_note is not None:
            row.resolution_note = resolution_note.strip() or None
        if corrected_sql is not None:
            row.corrected_sql = corrected_sql.strip() or None

        # ---------- 沉淀范例库（同一事务内，避免嵌套 session 死锁） ----------
        if save_to_example:
            if resolution_types is not None:
                final_resolution_types = list(validated_resolution_types or [])
            else:
                final_resolution_types = list(row.resolution_types or [])
            if "加范例" not in final_resolution_types:
                final_resolution_types.append("加范例")
            row.resolution_types = final_resolution_types

            example = (
                db.get(SqlExample, row.example_id) if row.example_id is not None else None
            )
            if example is not None:
                example.question = final_question
                example.sql_text = final_sql
                example.verified = 1
                example.enabled = 1
                if example_domain is not None:
                    example.domain = domain_value
                pool_info = example_admin._classify_example_tables(
                    db, row.ds_id, [final_sql], apply=True
                )
                row.example_id = example.id
                example_result = {
                    "exampleId": example.id,
                    "created": False,
                    **pool_info,
                }
                refresh_ds_id = row.ds_id
            else:
                example = SqlExample(
                    ds_id=row.ds_id,
                    question=final_question,
                    sql_text=final_sql,
                    domain=domain_value,
                    source="MANUAL",
                    verified=1,
                    enabled=1,
                )
                db.add(example)
                db.flush()
                pool_info = example_admin._classify_example_tables(
                    db, row.ds_id, [final_sql], apply=True
                )
                row.example_id = example.id
                example_result = {
                    "exampleId": example.id,
                    "created": True,
                    **pool_info,
                }
                refresh_ds_id = row.ds_id
                logger.info(
                    "审查记录 %s 沉淀范例：exampleId=%s，question=%r；自动入池=%s，无字段=%s，缺表=%s",
                    review_id,
                    example.id,
                    final_question[:50],
                    pool_info["poolAddedTables"],
                    pool_info["noColumnTables"],
                    pool_info["missingTables"],
                )

        # ---------- 状态与处理时间 ----------
        original_status = row.status
        if status is not None:
            row.status = status
        final_status = row.status
        if final_status in ("RESOLVED", "IGNORED"):
            row.resolved_by = operator
            if row.resolved_at is None or (
                status is not None and status != original_status
            ):
                row.resolved_at = datetime.now()
        elif final_status == "PENDING":
            row.resolved_at = None
            row.resolved_by = None

        db.commit()
        db.refresh(row)
        review_data = _to_dict(row)

    if refresh_ds_id is not None and pool_info is not None:
        example_admin._refresh_schema_after_pool_change(refresh_ds_id, pool_info)

    return {"review": review_data, "exampleResult": example_result}


def delete_review(review_id: int) -> None:
    """删除审查记录（不删除已关联的 t_sql_example）。"""
    with PlatformSession() as db:
        row = db.get(SqlReview, review_id)
        if row is None:
            raise BizError("审查记录不存在")
        db.delete(row)
        db.commit()
