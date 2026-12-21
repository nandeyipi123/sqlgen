"""管理端系统服务（M3）：配置、提示词、统计、日志。"""

import logging
import re
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select

from app.core import app_config
from app.core.config import settings
from app.core.db import PlatformSession
from app.core.errors import BizError
from app.core.time_utils import format_dt, now_shanghai, today_start
from app.models import (
    AppConfig,
    ChatMessage,
    ChatSession,
    ColumnDict,
    Glossary,
    LlmCallLog,
    PromptTemplate,
    SqlExample,
    TableDict,
)
from app.services import review_service
from app.services.sql_format import pretty_sql

logger = logging.getLogger(__name__)

ALLOWED_MODES = ("AUTO", "SCHEMA", "MANUAL", "OFF")

# 允许在管理端修改的提示词（docs/04 §5.6）
# 全局 5 段 + 库级模板（O8：GENERATE_DS_<知识库id> / REPAIR_DS_<知识库id>，如 GENERATE_DS_2）
ALLOWED_PROMPT_CODES = (
    "GENERATE",
    "REPAIR",
    "COLUMN_NAMING",
    "ENUM_LABELING",
    "EXAMPLE_DESCRIBE",
)
ALLOWED_DS_PROMPT_PATTERN = re.compile(r"^(GENERATE|REPAIR)_DS_\d+$")


def is_prompt_code_allowed(code: str) -> bool:
    """该提示词 code 是否允许在管理端查看/编辑（全局 5 段或库级 *_DS_<id>）。"""
    return code in ALLOWED_PROMPT_CODES or bool(ALLOWED_DS_PROMPT_PATTERN.match(code or ""))

# 配置项的默认说明（新建配置键时写入 remark）
_CONFIG_REMARKS = {
    "exec_verify_mode": "试跑档位 AUTO(执行)/SCHEMA(仅EXPLAIN)/MANUAL/OFF",
    "daily_token_budget": "每日 token 预算",
    "llm_model": "大模型名称",
    "llm_base_url": "大模型接口地址",
    "app_title": "系统显示名称",
}


# ---------- 配置 ----------
def get_config() -> dict:
    """读取系统配置（apiKey 只读，不返回明文）。"""
    config = app_config.load_app_config()
    try:
        budget = int(config.get("daily_token_budget") or settings.daily_token_budget)
    except (TypeError, ValueError):
        budget = settings.daily_token_budget
    return {
        "execVerifyMode": config.get("exec_verify_mode", "AUTO"),
        "dailyTokenBudget": budget,
        "llmModel": config.get("llm_model", settings.llm_model),
        "llmBaseUrl": config.get("llm_base_url", settings.llm_base_url),
        "llmConfigured": settings.llm_configured,
        "appTitle": config.get("app_title", "电力营销 SQL 助手"),
    }


def set_config_value(key: str, value: str) -> None:
    """写一个配置项（不存在则新建）。"""
    with PlatformSession() as db:
        row = db.get(AppConfig, key)
        if row is None:
            db.add(
                AppConfig(
                    config_key=key,
                    config_value=value,
                    remark=_CONFIG_REMARKS.get(key),
                )
            )
        else:
            row.config_value = value
        db.commit()


def update_config(
    exec_verify_mode: str | None = None,
    daily_token_budget: int | None = None,
    llm_model: str | None = None,
) -> dict:
    """只允许改试跑档位 / 日预算 / 模型名。"""
    if exec_verify_mode is not None:
        mode = exec_verify_mode.strip().upper()
        if mode not in ALLOWED_MODES:
            raise BizError("试跑档位只能是 AUTO / SCHEMA / MANUAL / OFF")
        set_config_value("exec_verify_mode", mode)
    if daily_token_budget is not None:
        if daily_token_budget <= 0:
            raise BizError("每日 token 预算必须大于 0")
        set_config_value("daily_token_budget", str(daily_token_budget))
    if llm_model is not None:
        model = llm_model.strip()
        if not model:
            raise BizError("模型名不能为空")
        set_config_value("llm_model", model)
    return get_config()


# ---------- 提示词 ----------
def list_prompts() -> list[dict]:
    """列出全部提示词：全局 5 段 + 库级模板（GENERATE_DS_* / REPAIR_DS_*，如已 apply）。"""
    with PlatformSession() as db:
        rows = db.scalars(select(PromptTemplate).order_by(PromptTemplate.id)).all()
        return [
            {
                "code": row.code,
                "content": row.content,
                "remark": row.remark,
                "updatedAt": format_dt(row.updated_at),
            }
            for row in rows
        ]


def update_prompt(code: str, content: str) -> dict:
    """修改某段提示词（下次调用立即生效，无需重启）。

    允许：全局 5 段（GENERATE / REPAIR / COLUMN_NAMING / ENUM_LABELING / EXAMPLE_DESCRIBE）
    或库级模板（O8：GENERATE_DS_<知识库id> / REPAIR_DS_<知识库id>）。
    """
    if not is_prompt_code_allowed(code):
        raise BizError(
            "只能修改全局 5 段提示词（"
            + " / ".join(ALLOWED_PROMPT_CODES)
            + "）或库级模板（GENERATE_DS_<知识库id> / REPAIR_DS_<知识库id>）"
        )
    if not content or not content.strip():
        raise BizError("提示词内容不能为空")
    with PlatformSession() as db:
        row = db.scalars(select(PromptTemplate).where(PromptTemplate.code == code)).first()
        if row is None:
            raise BizError(f"提示词 {code} 不存在，请重新执行数据库迁移")
        row.content = content
        db.commit()
        return {
            "code": row.code,
            "content": row.content,
            "remark": row.remark,
            "updatedAt": format_dt(row.updated_at),
        }


# ---------- 统计 ----------
def get_stats(ds_id: int | None = None) -> dict:
    """管理端统计卡片数据；dsId 指定知识库时，字典类计数按该库统计，用量仍为全局。"""
    start = today_start()
    with PlatformSession() as db:
        calls, tokens, cost = db.execute(
            select(
                func.count(LlmCallLog.id),
                func.coalesce(func.sum(LlmCallLog.total_tokens), 0),
                func.coalesce(func.sum(LlmCallLog.cost), 0),
            ).where(LlmCallLog.created_at >= start)
        ).one()

        def ds_scoped(stmt):
            return stmt if ds_id is None else stmt.where(ColumnDict.ds_id == ds_id)

        reviewed_columns = db.execute(
            ds_scoped(
                select(func.count(ColumnDict.id)).where(ColumnDict.review_status.in_((1, 3)))
            )
        ).scalar_one()
        total_columns = db.execute(ds_scoped(select(func.count(ColumnDict.id)))).scalar_one()
        pending_columns = db.execute(
            ds_scoped(
                select(func.count(ColumnDict.id)).where(ColumnDict.review_status == 0)
            )
        ).scalar_one()
        glossary_stmt = select(func.count(Glossary.id)).where(Glossary.enabled == 1)
        if ds_id is not None:
            # 口径：全局（ds_id=0）+ 当前库专属
            glossary_stmt = glossary_stmt.where(or_(Glossary.ds_id == ds_id, Glossary.ds_id == 0))
        glossary_count = db.execute(glossary_stmt).scalar_one()
        example_stmt = select(func.count(SqlExample.id)).where(SqlExample.enabled == 1)
        if ds_id is not None:
            example_stmt = example_stmt.where(SqlExample.ds_id == ds_id)
        example_count = db.execute(example_stmt).scalar_one()
        pool_table_count = 0
        if ds_id is not None:
            pool_table_count = db.execute(
                select(func.count(TableDict.id)).where(
                    TableDict.ds_id == ds_id, TableDict.pool_status == 1
                )
            ).scalar_one()

        avg_elapsed = db.execute(
            select(func.avg(ChatMessage.elapsed_ms)).where(
                ChatMessage.role == "ASSISTANT",
                ChatMessage.created_at >= start,
                ChatMessage.exec_status.is_not(None),
            )
        ).scalar_one()

        def _exec_scope(stmt):
            """试跑成功率统计：传 ds_id 时按消息所属会话的知识库过滤（M33 P0）。"""
            if ds_id is None:
                return stmt
            return stmt.join(
                ChatSession, ChatMessage.session_id == ChatSession.id
            ).where(ChatSession.ds_id == ds_id)

        today_exec_total = db.execute(
            _exec_scope(
                select(func.count(ChatMessage.id)).where(
                    ChatMessage.role == "ASSISTANT",
                    ChatMessage.created_at >= start,
                    ChatMessage.exec_status.is_not(None),
                )
            )
        ).scalar_one()
        # SCHEMA 档位（EXPLAIN 结构校验通过）也计入成功（M33 P0：OK + SCHEMA_OK）
        today_exec_ok = db.execute(
            _exec_scope(
                select(func.count(ChatMessage.id)).where(
                    ChatMessage.role == "ASSISTANT",
                    ChatMessage.created_at >= start,
                    ChatMessage.exec_status.in_(("OK", "SCHEMA_OK")),
                )
            )
        ).scalar_one()

    config = app_config.load_app_config()
    try:
        budget = int(config.get("daily_token_budget") or settings.daily_token_budget)
    except (TypeError, ValueError):
        budget = settings.daily_token_budget
    used_tokens = int(tokens or 0)
    success_rate = (
        round(int(today_exec_ok) / int(today_exec_total) * 100, 2) if today_exec_total else 0.0
    )
    return {
        "dsId": ds_id,
        "todayCalls": int(calls or 0),
        "todayTokens": used_tokens,
        "todayCost": round(float(cost or 0), 6),
        "budget": budget,
        "budgetUsedPct": round(used_tokens / budget * 100, 2) if budget > 0 else 0.0,
        "reviewedColumns": int(reviewed_columns),
        "totalColumns": int(total_columns),
        "pendingColumns": int(pending_columns),
        "glossaryCount": int(glossary_count),
        "exampleCount": int(example_count),
        "templateExamples": int(example_count),
        "poolTableCount": int(pool_table_count),
        "avgElapsedMs": int(avg_elapsed) if avg_elapsed is not None else None,
        "successRate": success_rate,
    }


# ---------- 日志 ----------
def list_llm_logs(
    page: int = 1,
    size: int = 20,
    date: str | None = None,
    ds_id: int | None = None,
) -> dict:
    """LLM 调用日志（可按日期 / 知识库过滤）。

    ds_id 不为空时通过 session_id → t_chat_session.ds_id 关联过滤；
    离线评测记录 session_id 为空，会被排除并在响应里注明。
    """
    page = max(page, 1)
    size = min(max(size, 1), 100)
    with PlatformSession() as db:
        stmt = select(LlmCallLog, ChatSession.ds_id).outerjoin(
            ChatSession, ChatSession.id == LlmCallLog.session_id
        )
        if date:
            start, end = _parse_day_range(date)
            stmt = stmt.where(LlmCallLog.created_at >= start, LlmCallLog.created_at < end)
        note = None
        excluded_no_session = 0
        if ds_id is not None:
            stmt = stmt.where(ChatSession.ds_id == ds_id)
            # 统计被排除的"无会话"记录（评测/后台调用），让前端能解释数量差
            no_session_stmt = select(func.count(LlmCallLog.id)).where(
                LlmCallLog.session_id.is_(None)
            )
            if date:
                start, end = _parse_day_range(date)
                no_session_stmt = no_session_stmt.where(
                    LlmCallLog.created_at >= start, LlmCallLog.created_at < end
                )
            excluded_no_session = int(db.execute(no_session_stmt).scalar_one())
            note = (
                "已按知识库过滤；离线评测/后台调用（session_id 为空）"
                f"共 {excluded_no_session} 条未计入"
            )
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = db.execute(
            stmt.order_by(LlmCallLog.id.desc()).offset((page - 1) * size).limit(size)
        ).all()
        items = [
            {
                "id": row.id,
                "sessionId": row.session_id,
                "messageId": row.message_id,
                "knowledgeBaseId": session_ds_id,
                "callType": row.call_type,
                "model": row.model,
                "promptTokens": row.prompt_tokens,
                "completionTokens": row.completion_tokens,
                "totalTokens": row.total_tokens,
                "cost": float(row.cost) if row.cost is not None else None,
                "elapsedMs": row.elapsed_ms,
                "ok": bool(row.ok),
                "errorMsg": row.error_msg,
                "createdAt": format_dt(row.created_at),
            }
            for row, session_ds_id in rows
        ]
    return {
        "list": items,
        "total": int(total),
        "page": page,
        "size": size,
        "dsId": ds_id,
        "note": note,
        "excludedNoSession": excluded_no_session,
    }


def list_chat_logs(
    page: int = 1,
    size: int = 20,
    exec_status: str | None = None,
    ds_id: int | None = None,
    *,
    message_id: int | None = None,
    operator_name: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    keyword: str | None = None,
) -> dict:
    """问答日志（按知识库；失败的可以【存为范例】）。"""
    page = max(page, 1)
    size = min(max(size, 1), 100)
    with PlatformSession() as db:
        stmt = (
            select(ChatMessage, ChatSession.ds_id)
            .join(ChatSession, ChatSession.id == ChatMessage.session_id)
            .where(ChatMessage.role == "ASSISTANT")
        )
        if ds_id is not None:
            stmt = stmt.where(ChatSession.ds_id == ds_id)
        if exec_status:
            stmt = stmt.where(ChatMessage.exec_status == exec_status)
        if message_id is not None:
            stmt = stmt.where(ChatMessage.id == message_id)
        if operator_name and operator_name.strip():
            stmt = stmt.where(
                ChatMessage.operator_name.like(f"%{operator_name.strip()}%")
            )
        if date_from and date_from.strip():
            start, _ = _parse_day_range(date_from.strip())
            stmt = stmt.where(ChatMessage.created_at >= start)
        if date_to and date_to.strip():
            _, end = _parse_day_range(date_to.strip())
            stmt = stmt.where(ChatMessage.created_at < end)
        if keyword and keyword.strip():
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(
                    ChatMessage.question.like(like),
                    ChatMessage.sql_text.like(like),
                )
            )
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = db.execute(
            stmt.order_by(ChatMessage.id.desc()).offset((page - 1) * size).limit(size)
        ).all()
        review_map = review_service.get_review_map_by_messages(
            [row.id for row, _ in rows]
        )
        items = []
        for row, session_ds_id in rows:
            info = review_map.get(row.id)
            items.append(
                {
                    "id": row.id,
                    "sessionId": row.session_id,
                    "knowledgeBaseId": session_ds_id,
                    "question": row.question,
                    "sql": row.sql_text,
                    "sqlPretty": pretty_sql(row.sql_text or ""),
                    "explain": row.explain,
                    "execStatus": row.exec_status,
                    "execError": row.exec_error,
                    "rowCount": row.row_count,
                    "repairRounds": row.repair_rounds,
                    "elapsedMs": row.elapsed_ms,
                    "promptTokens": row.prompt_tokens,
                    "completionTokens": row.completion_tokens,
                    "cost": float(row.cost) if row.cost is not None else None,
                    "operatorName": row.operator_name,
                    "createdAt": format_dt(row.created_at),
                    "reviewId": info["id"] if info else None,
                    "reviewStatus": info["status"] if info else None,
                }
            )
    return {"list": items, "total": int(total), "page": page, "size": size}


def _parse_day_range(date_text: str) -> tuple[datetime, datetime]:
    """把 yyyy-MM-dd 解析成 [当天 00:00, 次日 00:00)。"""
    try:
        day = datetime.strptime(date_text, "%Y-%m-%d")
    except ValueError as exc:
        raise BizError("日期格式应为 yyyy-MM-dd") from exc
    return day, day + timedelta(days=1)
