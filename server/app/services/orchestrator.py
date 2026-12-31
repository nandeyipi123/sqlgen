"""生成流水线（系统的心脏）：中文问题 → 生成 SQL → 硬校验 → 只读试跑 → 修复 → SSE 事件。

用**同步生成器**实现（docs/02 §1.3）：Starlette 会自动把它放到线程池里跑，
不写 async，避免同步数据库/HTTP 调用阻塞事件循环。

事件序列（docs/04 §3.1）：
    stage RECALL → stage GENERATING → stage VALIDATING →（必要时 REPAIR）→
    stage VERIFYING →（必要时 REPAIR）→ result 或 error
"""

import json
import logging
import re
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select

from app.core import app_config
from app.core.config import settings
from app.core.db import PlatformSession
from app.core.errors import BudgetExceededError
from app.core.time_utils import format_dt, now_shanghai
from app.models import ChatMessage, ChatSession, Datasource
from app.services import example_match, example_service, prompt_builder, query_rewrite, sql_guard
from app.services.exec_verifier import ExecResult, explain, verify
from app.services.llm_client import LlmResult, estimate_cost, llm_client
from app.services.llm_json import normalize_llm_sql_json, parse_json_object
from app.services.schema_context import schema_context
from app.services.schema_utils import bare_table_name, resolve_table_name
from app.services.sql_format import pretty_sql

logger = logging.getLogger(__name__)

# 全局并发上限：十几人同时点也不至于把大模型打爆（docs/02 §1.3）
SEMAPHORE = threading.Semaphore(5)

# 单次问答总时限（契约：90 秒）
TOTAL_TIMEOUT_SECONDS = 90

# 校验失败最多修复 1 次；试跑失败最多修复 2 次
MAX_VALIDATE_REPAIRS = 1
MAX_EXEC_REPAIRS = 2

# 系统常规提醒：不向前端透出（sql_guard.check 自身仍保留，兼容既有单测）
_SQL_NO_LIMIT_WARNING = "SQL 未写 LIMIT，试跑时会外层包装 LIMIT（原 SQL 不修改）"

# 问题长度上限（docs/04 §7）
MAX_QUESTION_LENGTH = 500

# 模型输出不是合法 JSON（常见：max_tokens 截断）时，追加这条 user 指令做一次格式修复
FORMAT_REPAIR_PROMPT = (
    "你上一次的输出不是合法 JSON，或因为长度限制被截断。"
    "请只输出一个 JSON 对象（不要 markdown 代码块、不要多余解释），格式："
    '{"sql":"单行 SQL","explain":"一句话说明","assumptions":["..."],'
    '"tables":["..."],"confidence":0.8}。SQL 请保持紧凑，不要输出注释。'
)

# 试跑失败里出现这些字样，说明是"业务库连不上"而不是 SQL 写错，不重试直接降级
_CONNECTION_ERROR_MARKERS = (
    "can't connect",
    "connection refused",
    "unknown mysql server host",
    "lost connection",
    "timed out",
    "timeout",
    "too many connections",
    "连接",
)

STAGE_MESSAGES = {
    "RECALL": "正在匹配表结构...",
    "GENERATING": "正在生成 SQL...",
    "VALIDATING": "校验字段合法性...",
    "VERIFYING": "试跑验证中...",
}


@dataclass
class SseEvent:
    """一个 SSE 事件。to_sse() 保证 data 是**单行 JSON**（契约要求）。"""

    event: str
    data: dict

    def to_sse(self) -> str:
        payload = json.dumps(self.data, ensure_ascii=False, separators=(",", ":"))
        return f"event: {self.event}\ndata: {payload}\n\n"


class _ChatError(Exception):
    """会话/参数类错误（直接回 error 事件）。"""


class _PipelineTimeout(Exception):
    """超过 90 秒总时限。"""


# ---------- 事件构造 ----------
def _stage(
    stage: str,
    session_id: int | None = None,
    message_id: int | None = None,
    msg: str | None = None,
) -> SseEvent:
    data: dict = {
        "stage": stage,
        "msg": msg if msg is not None else STAGE_MESSAGES[stage],
        "messageId": message_id,
    }
    if session_id is not None:
        data["sessionId"] = session_id
    return SseEvent("stage", data)


def _error(
    msg: str,
    message_id: int | None = None,
    retryable: bool = True,
    code: int = 500,
) -> SseEvent:
    return SseEvent(
        "error",
        {"msg": msg, "messageId": message_id, "retryable": retryable, "code": code},
    )


def _result(session_id: int, message: dict) -> SseEvent:
    return SseEvent("result", {"sessionId": session_id, "message": message})


# ---------- 主流水线 ----------
def run(
    session_id: int | None,
    question: str,
    operator: str,
    persist: bool = True,
    ds_id: int | None = None,
) -> Iterator[SseEvent]:
    """执行一次完整问答，边跑边 yield 事件。

    参数：
        session_id: 会话 id；None 表示新建会话
        question: 用户问题
        operator: 使用人姓名（来自 token）
        persist: 是否写 t_chat_message / t_chat_session。
                 离线评测（app/tools/eval_run.py）传 False，避免污染用户历史。
        ds_id: 知识库（数据源）id；None 用默认库。已有会话沿用会话绑定的 ds_id。
    """
    started = time.perf_counter()
    deadline = started + TOTAL_TIMEOUT_SECONDS

    # 并发限流：拿不到信号量直接返回 429 语义错误
    if not SEMAPHORE.acquire(timeout=TOTAL_TIMEOUT_SECONDS):
        yield _error("当前并发请求过多，请稍后再试", code=429, retryable=True)
        return

    message_id: int | None = None
    created_at: datetime = now_shanghai()
    elapsed_ms = 0
    # 不落库时（评测）不关联任何会话
    if not persist:
        session_id = None
        if ds_id is None:
            ds_id = schema_context.default_ds_id()

    # 落库用的状态（finally 里统一保存，保证异常也不丢记录）
    state: dict = {
        "ds_id": ds_id,
        "sql": "",
        "explain": "",
        "assumptions": [],
        "tables": [],
        "confidence": None,
        "exec_status": None,
        "exec_error": None,
        "row_count": None,
        "row_count_capped": False,
        "columns": [],
        "rows": [],
        "repair_rounds": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "cost": 0.0,
        "warnings": [],
        "null_columns": [],
    }

    # 方案 A：多轮追问改写后的有效问题/历史/继承表/补全说明（finally 落库也需使用）
    effective_question = question
    effective_history: list[dict] = []
    prev_tables: list[str] | None = None
    rewrite_note: str | None = None

    try:
        # ① 预算预检：超预算不建会话（docs/04 §7）
        try:
            llm_client.ensure_budget()
        except BudgetExceededError as exc:
            yield _error(exc.msg, code=429, retryable=False)
            return

        # ② 建/取会话，写 USER + ASSISTANT 两条消息（ASSISTANT 先做占位，拿到 id）
        if persist:
            try:
                session_id, message_id, created_at, ds_id = _prepare_messages(
                    session_id, question, operator, ds_id
                )
                state["ds_id"] = ds_id
            except _ChatError as exc:
                yield _error(str(exc), code=400, retryable=False)
                return

        # ③ 召回：拼 schema / 口径 / 范例（只用当前知识库的知识）
        yield _stage("RECALL", session_id=session_id)
        history = _load_history(session_id, message_id) if persist and message_id else []
        effective_history = history
        if history:
            # 多轮追问改写（方案 A）：只在有历史时触发，首轮零开销
            if settings.enable_query_rewrite and not query_rewrite.looks_self_contained_new_question(
                question
            ):
                yield _stage(
                    "RECALL", session_id=session_id, msg="正在结合上下文理解追问..."
                )
            rw = query_rewrite.rewrite_followup(
                question,
                history,
                session_id=session_id,
                llm_caller=lambda msgs: _call_llm(msgs, "REWRITE", session_id, deadline),
            )
            if rw.prompt_tokens or rw.completion_tokens:
                _add_usage(
                    state,
                    LlmResult(
                        prompt_tokens=rw.prompt_tokens,
                        completion_tokens=rw.completion_tokens,
                        ok=True,
                    ),
                )
            if not rw.is_followup:
                # 无关新话题：隔离上下文，不继承上一轮历史/表
                effective_history = []
                prev_tables = None
            else:
                effective_question = rw.standalone_question or question
                if rw.keep_prev_tables and history[-1].get("tables"):
                    prev_tables = list(history[-1]["tables"])
                if rw.rewritten:
                    rewrite_note = f"根据追问「{question}」，已结合上下文补全完整需求"
            logger.info(
                "追问改写：is_followup=%s，rewritten=%s，keep_prev_tables=%s，"
                "skipped_reason=%s，effective_question=%s",
                rw.is_followup,
                rw.rewritten,
                rw.keep_prev_tables,
                rw.skipped_reason,
                effective_question[:100],
            )
        try:
            build_kwargs: dict = {
                "history": effective_history,
                "ds_id": ds_id,
            }
            if prev_tables is not None:
                build_kwargs["prev_tables"] = prev_tables
            build = prompt_builder.build_generate_messages(effective_question, **build_kwargs)
        except RuntimeError as exc:
            yield _error(str(exc), message_id=message_id, code=500, retryable=False)
            return
        logger.info(
            "召回完成：schema %s 字，口径 %s 字，范例 %s 条，prompt 约 %s tokens%s",
            len(build.schema_text),
            len(build.glossary_text),
            len(build.examples),
            build.token_estimate,
            f"（已裁剪 {build.trimmed}）" if build.trimmed else "",
        )
        # O10：保存首轮上下文（修复时带上口径/首条范例/首轮注入表）
        initial_glossary_text = build.glossary_text or ""
        primary_example_text = ""
        if build.examples:
            first_example = build.examples[0]
            primary_example_text = (
                f"问题：{first_example.question}\nSQL：\n{(first_example.sql_text or '').strip()}"
            )[:1500]
        initial_tables = _extract_schema_tables(build.schema_text)

        # O11-A：条件触发两阶段生成（PLAN_TABLES → 重新组装 GENERATE）
        requested_for_trigger = build.requested_columns
        if not requested_for_trigger:
            try:
                requested_for_trigger = example_match.parse_requested_columns(effective_question)
            except Exception:  # noqa: BLE001
                requested_for_trigger = []
        case_hit = bool(build.matched_examples)
        core_table_count = len(
            [table for table in schema_context.get_tables(ds_id) if table.pool_status == 1 and table.columns]
        )
        missing_for_trigger = build.missing_columns
        two_stage_trigger = bool(
            settings.two_stage_on_missing
            and core_table_count > 20
            and (
                (case_hit and len(missing_for_trigger) >= 2)
                or (bool(requested_for_trigger) and not case_hit)
            )
        )
        if two_stage_trigger:
            plan_tables: list[str] = []
            try:
                plan_messages = prompt_builder.build_table_plan_messages(
                    effective_question,
                    missing_for_trigger,
                    ds_id,
                    glossary_text=build.glossary_text,
                )
                plan_result = _call_llm(
                    plan_messages, "PLAN_TABLES", session_id, deadline
                )
                _add_usage(state, plan_result)
                plan_cost = estimate_cost(
                    plan_result.prompt_tokens, plan_result.completion_tokens
                )
                if plan_result.ok:
                    plan_tables = _parse_plan_tables(
                        plan_result.content,
                        schema_context.get_whitelist(ds_id),
                        default_schema=schema_context.get_db_schema(ds_id),
                    )
                logger.info(
                    "两阶段规划 PLAN_TABLES：触发（case_hit=%s，missing=%s，requested=%s，core=%s），"
                    "选表 %s，prompt_tokens=%s，completion_tokens=%s，cost≈%.6f",
                    case_hit,
                    missing_for_trigger,
                    requested_for_trigger,
                    core_table_count,
                    plan_tables,
                    plan_result.prompt_tokens,
                    plan_result.completion_tokens,
                    plan_cost,
                )
                if plan_tables:
                    step2_kwargs: dict = {
                        "history": effective_history,
                        "ds_id": ds_id,
                        "plan_tables": plan_tables,
                    }
                    if prev_tables is not None:
                        step2_kwargs["prev_tables"] = prev_tables
                    build = prompt_builder.build_generate_messages(
                        effective_question, **step2_kwargs
                    )
                    # O10/O11-A：Step2 重建 prompt 后同步更新修复上下文
                    initial_tables = _extract_schema_tables(build.schema_text)
                    initial_glossary_text = build.glossary_text or ""
                    if build.examples:
                        first_example = build.examples[0]
                        primary_example_text = (
                            f"问题：{first_example.question}\nSQL：\n"
                            f"{(first_example.sql_text or '').strip()}"
                        )[:1500]
                    logger.info(
                        "两阶段 Step2：规划表 %s 并入 Schema，重建 prompt（%s tokens）",
                        plan_tables,
                        build.token_estimate,
                    )
                else:
                    logger.warning("PLAN_TABLES 未返回有效核心表，静默回退单步生成")
            except Exception:  # noqa: BLE001 - 规划失败绝不能阻断生成
                logger.warning("PLAN_TABLES 调用/解析异常，静默回退单步生成", exc_info=True)

        # ④ 生成 SQL
        yield _stage("GENERATING", message_id=message_id)
        generated = _call_llm(build.messages, "GENERATE", session_id, deadline)
        _add_usage(state, generated)
        if not generated.ok:
            state["exec_error"] = generated.error
            retryable = "API Key" not in (generated.error or "")
            yield _error(generated.error or "大模型调用失败", message_id=message_id, code=500, retryable=retryable)
            return

        # 范例被使用，次数 +1（用于后续排序）
        example_service.increment_usage([hit.id for hit in build.examples])

        parsed = normalize_llm_sql_json(generated.content)
        if parsed is None:
            # 常见原因：max_tokens 截断导致 JSON 不完整。自动做一次"只输出 JSON"的格式修复
            reason = (
                "输出被截断（finish_reason=length）"
                if generated.truncated
                else "输出不是合法 JSON"
            )
            logger.warning("模型输出格式不合法（%s），触发格式修复重试", reason)
            state["repair_rounds"] += 1
            repair_messages = list(build.messages) + [
                {"role": "user", "content": FORMAT_REPAIR_PROMPT}
            ]
            repaired = _call_llm(
                repair_messages, "FORMAT_REPAIR", session_id, deadline
            )
            _add_usage(state, repaired)
            if repaired.ok:
                parsed = normalize_llm_sql_json(repaired.content)
            if parsed is None:
                state["exec_status"] = "ERROR"
                state["exec_error"] = "模型输出格式不合法（可能被截断），已自动重试一次"
                yield _error(
                    "模型输出格式不合法（可能被输出长度截断），已自动重试一次；"
                    "请重试，或按标准格式把问题拆小/换个说法",
                    message_id=message_id,
                    code=500,
                    retryable=True,
                )
                return
            logger.info("格式修复重试成功：repairRounds=%s", state["repair_rounds"])
        _apply_parsed(state, parsed)
        _prepend_rewrite_note(state, rewrite_note)

        # ⑤ 硬校验 + 校验修复（≤1 次）；白名单只用当前知识库的核心表
        yield _stage("VALIDATING", message_id=message_id)
        whitelist = schema_context.get_whitelist(ds_id)
        requested_columns: list[str] = []
        try:
            requested_columns = example_match.parse_requested_columns(effective_question)
        except Exception:  # noqa: BLE001
            requested_columns = []
        org_numbers = sql_guard.extract_org_nos(effective_question)
        has_ac_org = any(bare_table_name(name).lower() == "ac_org" for name in whitelist)
        strict_standard = bool(
            (requested_columns or org_numbers) and (ds_id != 1 or has_ac_org)
        )
        guard = _guard_with_state(
            state,
            effective_question,
            requested_columns,
            strict_standard,
            ds_id,
        )
        validate_repairs = 0
        while not guard.ok and validate_repairs < MAX_VALIDATE_REPAIRS:
            validate_repairs += 1
            state["repair_rounds"] += 1
            logger.warning("SQL 校验失败，触发修复：%s", guard.errors)
            repair, result = _call_repair(
                effective_question,
                state["sql"],
                "；".join(guard.errors),
                guard.tables,
                session_id,
                deadline,
                ds_id,
                initial_tables=initial_tables,
                glossary_text=initial_glossary_text,
                primary_example_text=primary_example_text,
            )
            _add_usage(state, result)
            if not repair.ok or repair.parsed is None:
                break
            _apply_parsed(state, repair.parsed)
            _prepend_rewrite_note(state, rewrite_note)
            guard = _guard_with_state(
                state,
                effective_question,
                requested_columns,
                strict_standard,
                ds_id,
            )

        if not guard.ok:
            reason = "；".join(guard.errors[:3])
            state["exec_status"] = "ERROR"
            state["exec_error"] = reason
            yield _error(
                f"生成的 SQL 未通过校验：{reason}，请换个说法或补充条件",
                message_id=message_id,
                code=400,
                retryable=True,
            )
            return

        # 以 SqlGuard 抽取到的表为准（模型自述不可信，docs/03 §5）
        if guard.tables:
            state["tables"] = guard.tables

        # ⑥ 试跑验证（按档位；库级 > 全局；AUTO 执行 / SCHEMA 只 EXPLAIN / MANUAL / OFF）
        mode = _exec_mode(ds_id)
        state["verify_mode"] = mode
        if mode == "OFF":
            state["exec_status"] = "SKIPPED"
        elif mode == "MANUAL":
            state["exec_status"] = "UNVERIFIED"
        else:
            yield _stage("VERIFYING", message_id=message_id)
            state["exec_status"] = _verify_with_repair(
                state,
                effective_question,
                session_id,
                deadline,
                ds_id,
                mode,
                requested_columns=requested_columns,
                strict_standard=strict_standard,
                initial_tables=initial_tables,
                glossary_text=initial_glossary_text,
                primary_example_text=primary_example_text,
            )

        # ⑦ 推送结果
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        _prepend_rewrite_note(state, rewrite_note)
        message = _build_result_message(
            message_id, effective_question, state, elapsed_ms, created_at
        )
        # 方案 A：result.question 为改写后完整问题，原话作为 additive 字段透出
        message["rawQuestion"] = question
        yield _result(session_id, message)

    except BudgetExceededError as exc:
        # 生成过程中才超预算（并发场景）：同样返回 429 语义
        yield _error(exc.msg, message_id=message_id, code=429, retryable=False)
    except _PipelineTimeout:
        logger.warning("问答超时（%s 秒）：%s", TOTAL_TIMEOUT_SECONDS, question)
        yield _error(
            f"生成超时（超过 {TOTAL_TIMEOUT_SECONDS} 秒），请重试或换个说法",
            message_id=message_id,
            code=500,
            retryable=True,
        )
    except Exception:  # noqa: BLE001 - 异常也要变成 error 事件，不能静默断开
        logger.exception("流水线未预期异常：%s", question)
        yield _error("服务端异常，请稍后重试", message_id=message_id, code=500, retryable=True)
    finally:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        state["cost"] = estimate_cost(state["prompt_tokens"], state["completion_tokens"])
        if state["sql"] and state["exec_status"] is None:
            state["exec_status"] = "SKIPPED"
            if not state["exec_error"]:
                state["exec_error"] = "连接中断或流程未完成，未执行结构校验"
        if persist and message_id is not None:
            _prepend_rewrite_note(state, rewrite_note)
            _save_assistant_message(
                message_id, session_id, effective_question, state, elapsed_ms
            )
        SEMAPHORE.release()


# ---------- 会话与消息 ----------
def _prepare_messages(
    session_id: int | None,
    question: str,
    operator: str,
    ds_id: int | None = None,
) -> tuple[int, int, datetime, int]:
    """建/取会话，并写入 USER 与 ASSISTANT（占位）两条消息。

    返回 (session_id, assistant_message_id, created_at, 会话绑定的 ds_id)。
    新建会话时使用传入 ds_id（为空则默认知识库）；已有会话沿用原 ds_id（不允许中途换库）。
    """
    with PlatformSession() as db:
        if session_id is not None:
            session = db.get(ChatSession, session_id)
            if session is None or session.operator_name != operator:
                raise _ChatError("会话不存在或已删除，请新建会话")
        else:
            resolved_ds_id = ds_id if ds_id is not None else schema_context.default_ds_id()
            if resolved_ds_id is None:
                raise _ChatError("还没有可用的知识库，请先在管理端配置数据源")
            session = ChatSession(
                title=question[:50],
                operator_name=operator,
                message_count=0,
                ds_id=resolved_ds_id,
            )
            db.add(session)
            db.flush()

        created_at = now_shanghai()
        user_message = ChatMessage(
            session_id=session.id,
            role="USER",
            operator_name=operator,
            question=question,
            created_at=created_at,
        )
        assistant_message = ChatMessage(
            session_id=session.id,
            role="ASSISTANT",
            operator_name=operator,
            question=question,
            created_at=created_at,
        )
        db.add_all([user_message, assistant_message])
        db.commit()
        return session.id, assistant_message.id, created_at, session.ds_id


def _load_history(session_id: int, current_message_id: int) -> list[dict]:
    """取本会话最近 2 轮已完成的问答（多轮修订用）。"""
    with PlatformSession() as db:
        rows = db.scalars(
            select(ChatMessage)
            .where(
                ChatMessage.session_id == session_id,
                ChatMessage.role == "ASSISTANT",
                ChatMessage.id < current_message_id,
                ChatMessage.sql_text.is_not(None),
            )
            .order_by(ChatMessage.id.desc())
            .limit(2)
        ).all()
    return [
        {
            "question": row.question or "",
            "sql": row.sql_text or "",
            "tables": list(row.tables_used) if isinstance(row.tables_used, list) else [],
        }
        for row in reversed(rows)
    ]


def _save_assistant_message(
    message_id: int,
    session_id: int | None,
    question: str,
    state: dict,
    elapsed_ms: int,
) -> None:
    """把本次结果写回 t_chat_message，并维护会话的 message_count / title。"""
    try:
        with PlatformSession() as db:
            message = db.get(ChatMessage, message_id)
            if message is None:
                return
            # 方案 A：ASSISTANT 行回写改写后的完整问题（USER 行保留用户原话，绝不改）
            message.question = question
            message.sql_text = state["sql"] or None
            message.explain = state["explain"] or None
            message.assumptions = state["assumptions"] or None
            message.tables_used = state["tables"] or None
            message.confidence = state["confidence"]
            message.exec_status = state["exec_status"]
            message.exec_error = state["exec_error"][:1024] if state["exec_error"] else None
            message.row_count = state["row_count"]
            message.columns_json = state["columns"] or None
            message.rows_preview = state["rows"] or None
            message.repair_rounds = state["repair_rounds"]
            message.prompt_tokens = state["prompt_tokens"] or None
            message.completion_tokens = state["completion_tokens"] or None
            message.elapsed_ms = elapsed_ms
            message.cost = state["cost"] or None

            if session_id is not None:
                count = db.execute(
                    select(func.count(ChatMessage.id)).where(ChatMessage.session_id == session_id)
                ).scalar_one()
                session = db.get(ChatSession, session_id)
                if session is not None:
                    session.message_count = int(count)
                    if not session.title:
                        session.title = question[:50]
            db.commit()
    except Exception:  # noqa: BLE001 - 保存失败不影响已推送的结果
        logger.exception("保存问答消息失败（message_id=%s）", message_id)


def _extract_schema_tables(schema_text: str) -> list[str]:
    """从 schema 文本里提取注入表名（### 表名）。"""
    return re.findall(r"^### (\S+)", schema_text or "", flags=re.MULTILINE)


def _parse_plan_tables(
    content: str,
    whitelist: dict[str, set[str]],
    default_schema: str = "",
) -> list[str]:
    """解析 PLAN_TABLES 返回的 JSON，过滤核心池合法表名（最多 8 张、保序去重）。"""
    parsed = parse_json_object(content or "")
    if not isinstance(parsed, dict):
        return []
    raw_tables = parsed.get("tables")
    if not isinstance(raw_tables, list):
        return []
    pool = {name.lower(): name for name in whitelist}
    result: list[str] = []
    for raw in raw_tables:
        actual = resolve_table_name(str(raw), pool, default_schema)
        if actual and actual not in result:
            result.append(actual)
        if len(result) >= 8:
            break
    return result


def _prepend_rewrite_note(state: dict, note: str | None) -> None:
    """把追问补全说明去重后插入 assumptions 头部（方案 A）。"""
    if not note:
        return
    assumptions = [
        str(item) for item in (state.get("assumptions") or []) if item is not None
    ]
    assumptions = [item for item in assumptions if item != note]
    state["assumptions"] = [note] + assumptions


def _merge_null_assumptions(state: dict) -> None:
    """把 NULL AS 占位提醒去重后追加到 assumptions 末尾（随消息落库）。

    已有条目同时包含该 column 与 "null"（不区分大小写）时，视为已说明，不再重复追加。
    """
    assumptions = list(state.get("assumptions") or [])
    for column in state.get("null_columns") or []:
        if any(
            column in str(item) and "null" in str(item).lower()
            for item in assumptions
        ):
            continue
        note = f"未找到【{column}】对应字段，已用 NULL 占位"
        if note not in assumptions:
            assumptions.append(note)
    state["assumptions"] = assumptions


def _guard_with_state(
    state: dict,
    question: str,
    requested_columns: list[str],
    strict_standard: bool,
    ds_id: int | None,
    sql: str | None = None,
):
    """调用 sql_guard.check 并把 warnings/null_columns 同步到 state。"""
    guard = sql_guard.check(
        sql if sql is not None else state["sql"],
        whitelist=schema_context.get_whitelist(ds_id),
        question=question,
        requested_columns=requested_columns or None,
        strict_standard=strict_standard,
        ds_id=ds_id,
    )
    # 过滤系统常规的“未写 LIMIT”提醒，避免前端弹黄色警告条（guard 自身仍保留该 warning）
    state["warnings"] = [
        warning for warning in guard.warnings if warning != _SQL_NO_LIMIT_WARNING
    ]
    state["null_columns"] = list(guard.null_columns)
    _merge_null_assumptions(state)
    return guard


def _apply_parsed(state: dict, parsed: dict) -> None:
    """把解析出的模型输出写进状态。"""
    state["sql"] = parsed["sql"]
    state["explain"] = parsed["explain"]
    state["assumptions"] = parsed["assumptions"]
    state["tables"] = parsed["tables"]
    state["confidence"] = parsed["confidence"]


def _add_usage(state: dict, result: LlmResult) -> None:
    """累计 LLM token 用量。"""
    state["prompt_tokens"] += result.prompt_tokens
    state["completion_tokens"] += result.completion_tokens


# ---------- LLM 调用 ----------
def _ensure_time_left(deadline: float) -> None:
    if time.perf_counter() > deadline:
        raise _PipelineTimeout()


def _call_llm(
    messages: list[dict],
    call_type: str,
    session_id: int | None,
    deadline: float,
) -> LlmResult:
    """调大模型（带 90 秒总时限检查）。"""
    _ensure_time_left(deadline)
    return llm_client.chat(
        messages,
        json_mode=True,
        call_type=call_type,
        session_id=session_id,
    )


@dataclass
class _RepairResult:
    ok: bool
    parsed: dict | None
    error: str | None


def _call_repair(
    question: str,
    last_sql: str,
    error: str,
    involved_tables: list[str],
    session_id: int | None,
    deadline: float,
    ds_id: int | None = None,
    initial_tables: list[str] | None = None,
    glossary_text: str = "",
    primary_example_text: str = "",
) -> tuple[_RepairResult, LlmResult]:
    """发一次修复请求，返回 (修复结果, 原始 LLM 结果)。

    O10：候选表 = involved_tables ∪ initial_tables（保序、≤12），全量已审核字段
    （仍走 O1 枚举裁剪）；附首轮口径与参考范例；总 Prompt 控 ≤12000 tokens。
    """
    candidates: list[str] = []
    for name in list(involved_tables or []) + list(initial_tables or []):
        if name and name not in candidates:
            candidates.append(name)
    candidates = candidates[:12]
    field_error = "unknown column" in (error or "").lower() or (
        "字段" in (error or "") and "不存在" in (error or "")
    )
    if field_error:
        logger.info("修复报错为字段不存在，候选表按全量已审核字段构建：%s", candidates)

    def build_messages(
        tables: list[str], glossary: str, example_hint: str
    ) -> list[dict]:
        # O10 + O7：候选表全量字段；图谱补桥接表并附 JOIN 关系段
        schema_tables = {table.table_name.lower(): table for table in schema_context.get_tables(ds_id)}
        schema_table_names = {key: key for key in schema_tables}
        default_schema = schema_context.get_db_schema(ds_id)
        table_cols: dict[str, set[str]] = {}
        for name in tables:
            resolved_key = resolve_table_name(name, schema_table_names, default_schema)
            table = schema_tables.get(resolved_key) if resolved_key else None
            if table is not None:
                table_cols[table.table_name] = {
                    column.column_name for column in table.columns
                }
        graph_cols, join_markdown, _relations = schema_context.apply_join_graph(
            table_cols, ds_id
        )
        known = {name.lower() for name in tables}
        extra_tables = [
            name
            for name in graph_cols
            if name.lower() not in known and len(tables) < 14
        ]
        all_tables = list(tables)
        for name in extra_tables:
            if name not in all_tables:
                all_tables.append(name)
        relevant_schema = schema_context.build_schema_text(
            table_names=all_tables or None,
            question=question,
            ds_id=ds_id,
        )
        if join_markdown:
            relevant_schema += "\n\n" + join_markdown
        return prompt_builder.build_repair_messages(
            question=question,
            last_sql=last_sql,
            error=error,
            relevant_schema=relevant_schema,
            ds_id=ds_id,
            glossary_text=glossary,
            example_hint=example_hint,
        )

    messages = build_messages(candidates, glossary_text, primary_example_text)
    # 预算控制：先缩候选表，再去掉范例/口径，最后硬截断
    while (
        prompt_builder._estimate_messages(messages) > 12000
        and len(candidates) > 1
    ):
        candidates = candidates[: max(1, len(candidates) // 2)]
        messages = build_messages(candidates, glossary_text, primary_example_text)
    if prompt_builder._estimate_messages(messages) > 12000 and primary_example_text:
        messages = build_messages(candidates, glossary_text, "")
    if prompt_builder._estimate_messages(messages) > 12000 and glossary_text:
        messages = build_messages(candidates, glossary_text[:1200], "")
    if prompt_builder._estimate_messages(messages) > 12000:
        messages[0]["content"] = messages[0]["content"][: 12000 * 2]
    result = _call_llm(messages, "REPAIR", session_id, deadline)
    if not result.ok:
        return _RepairResult(ok=False, parsed=None, error=result.error), result
    parsed = normalize_llm_sql_json(result.content)
    return _RepairResult(ok=parsed is not None, parsed=parsed, error=None), result


def _verify_with_repair(
    state: dict,
    question: str,
    session_id: int | None,
    deadline: float,
    ds_id: int | None = None,
    mode: str = "AUTO",
    requested_columns: list[str] | None = None,
    strict_standard: bool = False,
    initial_tables: list[str] | None = None,
    glossary_text: str = "",
    primary_example_text: str = "",
) -> str:
    """验证 + 报错回灌修复（≤2 轮），返回最终 exec_status。

    mode=AUTO  → 真实执行（返回数据）
    mode=SCHEMA→ 只执行 EXPLAIN（验证表/字段/语法，不返回数据）→ SCHEMA_OK
    """
    runner = explain if mode == "SCHEMA" else verify
    exec_result = runner(state["sql"], ds_id=ds_id)
    exec_repairs = 0

    while not exec_result.ok and exec_repairs < MAX_EXEC_REPAIRS:
        # 业务库连不上：不修 SQL，直接降级为"未验证"（docs/06 §4 降级链）
        if _is_connection_error(exec_result.error):
            state["exec_error"] = f"业务库连接失败：{exec_result.error}，已降级为只生成不验证"
            logger.warning("业务库连接失败，降级为 SKIPPED：%s", exec_result.error)
            return "SKIPPED"

        exec_repairs += 1
        state["repair_rounds"] += 1
        logger.warning(
            "%s失败，触发第 %s 次修复：%s",
            "结构校验" if mode == "SCHEMA" else "试跑",
            exec_repairs,
            exec_result.error,
        )

        repair, result = _call_repair(
            question,
            state["sql"],
            exec_result.error or "执行失败",
            state["tables"],
            session_id,
            deadline,
            ds_id,
            initial_tables=initial_tables,
            glossary_text=glossary_text,
            primary_example_text=primary_example_text,
        )
        _add_usage(state, result)
        if not repair.ok or repair.parsed is None:
            state["exec_error"] = repair.error or exec_result.error
            break

        candidate = repair.parsed["sql"]
        candidate_guard = _guard_with_state(
            state,
            question,
            requested_columns or [],
            strict_standard,
            ds_id,
            sql=candidate,
        )
        if not candidate_guard.ok:
            exec_result = ExecResult(
                ok=False,
                error="修复后的 SQL 仍未通过校验：" + "；".join(candidate_guard.errors[:3]),
            )
            continue

        _apply_parsed(state, repair.parsed)
        _merge_null_assumptions(state)
        if candidate_guard.tables:
            state["tables"] = candidate_guard.tables
        exec_result = runner(state["sql"], ds_id=ds_id)

    if exec_result.ok:
        state["exec_error"] = None
        if mode == "SCHEMA":
            # 只校验结构：不返回数据、不显示行数
            state["row_count"] = None
            state["row_count_capped"] = False
            state["columns"] = []
            state["rows"] = []
            return "SCHEMA_OK"
        state["row_count"] = exec_result.row_count
        state["row_count_capped"] = exec_result.row_count_capped
        state["columns"] = exec_result.columns
        state["rows"] = exec_result.rows
        return "OK"

    state["exec_error"] = (
        f"{exec_result.error}（已尝试自动修复 {exec_repairs} 次）"
        if exec_repairs
        else exec_result.error
    )
    return "ERROR"


def _is_connection_error(error: str | None) -> bool:
    """判断试跑失败是不是"业务库连不上"。"""
    if not error:
        return False
    lowered = error.lower()
    return any(marker in lowered for marker in _CONNECTION_ERROR_MARKERS)


# ---------- 结果 ----------
def _exec_mode(ds_id: int | None = None) -> str:
    """当前试跑档位：库级 > 全局。

    - 库级（t_datasource.exec_verify_mode）非空则用它：demo 有数据/AUTO，epmp 结构库/SCHEMA
    - 否则回落全局 t_app_config.exec_verify_mode
    取值：AUTO（执行）/ SCHEMA（仅 EXPLAIN）/ MANUAL / OFF。
    """
    value = None
    if ds_id is not None:
        try:
            with PlatformSession() as db:
                row = db.get(Datasource, ds_id)
                value = (row.exec_verify_mode or "").strip().upper() if row else None
        except Exception:  # noqa: BLE001 - 配置读失败不影响主流程，回落全局
            logger.warning("读取数据源 %s 的试跑档位失败，回落全局配置", ds_id, exc_info=True)
    if not value:
        value = (app_config.load_app_config().get("exec_verify_mode") or "AUTO").upper()
    return value if value in ("AUTO", "SCHEMA", "MANUAL", "OFF") else "AUTO"


def _build_result_message(
    message_id: int,
    question: str,
    state: dict,
    elapsed_ms: int,
    created_at: datetime,
) -> dict:
    """按 docs/04 §3.1 组装 result 事件里的 message 对象（小驼峰）。"""
    return {
        "id": message_id,
        "knowledgeBaseId": state.get("ds_id"),
        "question": question,
        "sql": state["sql"],
        # 展示用格式化文本；原文 sql 不动（校验/试跑/复制都依赖原文）
        "sqlPretty": pretty_sql(state["sql"] or ""),
        "explain": state["explain"],
        "assumptions": state["assumptions"],
        "tables": state["tables"],
        "confidence": state["confidence"],
        "execStatus": state["exec_status"],
        "execError": state["exec_error"],
        "rowCount": state["row_count"],
        "rowCountCapped": state["row_count_capped"],
        "columns": state["columns"],
        "rows": state["rows"],
        "repairRounds": state["repair_rounds"],
        "elapsedMs": elapsed_ms,
        "createdAt": format_dt(created_at),
        # O9：告警与 NULL 占位列（additive，实时 result 透出；assumptions 里也已合并持久化）
        "warnings": state.get("warnings", []),
        "nullColumns": state.get("null_columns", []),
    }
