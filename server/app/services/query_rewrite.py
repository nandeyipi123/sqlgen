"""多轮追问 Query Rewrite（方案 A）：把追问短句补全成独立完整问题。

设计约定：
- 仅在会话历史非空时触发，首轮零开销；
- 快路径：明显是全新的、自包含的完整问题时不调大模型；
- 大模型失败/输出非法 JSON/解析失败时静默降级回退原问题，绝不阻断主流程；
- 输出严格 JSON：{"is_followup": true, "standalone_question": "...", "keep_prev_tables": true}。
"""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass

from app.core.config import settings
from app.services.llm_client import LlmResult, llm_client
from app.services.llm_json import parse_json_object

logger = logging.getLogger(__name__)

# 常见追问指代/增量词：出现任意一个就认为不是自包含新问题
_FOLLOWUP_WORDS = (
    "刚才",
    "上面",
    "上一",
    "同上",
    "这些",
    "他们",
    "她们",
    "它们",
    "再加",
    "再补",
    "去掉",
    "剔除",
    "排除",
    "改成",
    "换成",
    "改为",
    "顺便",
    "另外加",
    "按这个",
    "在这个基础上",
)

_ORG_NO_PATTERN = re.compile(r"组织编号[为是:：]?\s*[0-9]{4,12}")
_COLUMN_LIST_PATTERN = re.compile(
    r"(包括列?|包含列?|需要的?列|输出列|显示列)[为是]?[：:]"
)

_REWRITE_SYSTEM_PROMPT = """你是电力营销数据问答系统的多轮追问改写助手。请根据会话历史，判断用户当前输入是在承接上一轮追问/微调，还是一个无关的新话题。

判断规则：
1. 如果当前输入依赖上一轮的查询需求（例如“把销户的去掉”“再加一列台区名称”“换成 5100120”“按时间倒序”），说明是在承接上一轮追问/微调，输出 is_followup 为 true；
2. 如果当前输入是一个完整、独立、与上一轮无关的新问题，输出 is_followup 为 false。

改写规则：
- 当 is_followup=false 时：standalone_question 必须原样保留当前输入，keep_prev_tables 为 false；
- 当 is_followup=true 时：把当前输入与上一轮问题合并成一句独立完整的问题，并严格保留标准格式：
  * 有组织编号则保留上一轮组织编号，或按当前追问替换成新的组织编号；
  * 有“包括：列1、列2...”列清单时，在当前追问要求下增删改列，并继续以“包括：...”格式输出；
  * 把新的筛选条件、排序、时间范围等融入完整问题；
  * 如果是在原查询基础上增删列、改条件、改排序或改分组，keep_prev_tables 为 true；否则可为 false；
- 输出必须是一个合法 json 对象，不要 markdown 代码块，不要多余解释。

输出 json 格式：
{"is_followup": true, "standalone_question": "改写后的完整问题", "keep_prev_tables": true}
"""


@dataclass
class RewriteResult:
    """一次追问改写的判定与改写结果。"""

    is_followup: bool = True
    standalone_question: str = ""
    keep_prev_tables: bool = False
    rewritten: bool = False
    skipped_reason: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0


def looks_self_contained_new_question(question: str) -> bool:
    """快路径：明显是全新的自包含完整问题时返回 True（跳过改写 LLM 调用）。

    必须同时满足：
    - 长度 >= 25；
    - 含组织编号；
    - 含列清单标记；
    - 不含任何常见追问指代/增量词。
    """
    text = (question or "").strip()
    if len(text) < 25:
        return False
    if not _ORG_NO_PATTERN.search(text):
        return False
    if not _COLUMN_LIST_PATTERN.search(text):
        return False
    if any(word in text for word in _FOLLOWUP_WORDS):
        return False
    return True


def _tables_text(raw_tables) -> str:
    if isinstance(raw_tables, str):
        return raw_tables
    if isinstance(raw_tables, (list, tuple)):
        return ",".join(str(item) for item in raw_tables if item)
    return ""


# 追问改写时每轮历史 SQL 最多保留字符数（覆盖复杂多表/UNION 的完整 WHERE/GROUP/ORDER）
_HISTORY_SQL_MAX_CHARS = 4000


def build_rewrite_messages(question: str, history: list[dict]) -> list[dict]:
    """组装追问改写请求：system + 最近 2 轮历史 + 当前输入。"""
    rounds = list(history or [])[-2:]
    history_lines: list[str] = []
    for index, item in enumerate(rounds, start=1):
        item = item or {}
        item_question = str(item.get("question") or "")
        tables = _tables_text(item.get("tables"))
        sql = str(item.get("sql") or "")[:_HISTORY_SQL_MAX_CHARS]
        history_lines.append(
            f"【第 {index} 轮】\n"
            f"问题：{item_question}\n"
            f"涉及表：{tables}\n"
            f"SQL：\n{sql}"
        )
    history_text = "\n\n".join(history_lines) if history_lines else "（无历史）"
    user_content = (
        "## 历史对话\n"
        f"{history_text}\n\n"
        "## 当前用户输入\n"
        f"{(question or '').strip()}\n\n"
        "请判断当前输入是否为追问并输出 json。"
    )
    return [
        {"role": "system", "content": _REWRITE_SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]


def rewrite_followup(
    question: str,
    history: list[dict] | None,
    *,
    session_id: int | None = None,
    llm_caller: Callable[[list[dict]], LlmResult] | None = None,
) -> RewriteResult:
    """判断并改写多轮追问；任何失败都静默降级回退原问题。"""
    raw = (question or "").strip()
    if not history:
        return RewriteResult(
            is_followup=False,
            standalone_question=raw,
            keep_prev_tables=False,
            rewritten=False,
            skipped_reason="no_history",
        )
    if not settings.enable_query_rewrite:
        return RewriteResult(
            is_followup=True,
            standalone_question=raw,
            keep_prev_tables=False,
            rewritten=False,
            skipped_reason="disabled",
        )
    if looks_self_contained_new_question(raw):
        return RewriteResult(
            is_followup=False,
            standalone_question=raw,
            keep_prev_tables=False,
            rewritten=False,
            skipped_reason="self_contained",
        )

    messages = build_rewrite_messages(raw, history)
    caller = llm_caller or (
        lambda msgs: llm_client.chat(
            msgs, json_mode=True, call_type="REWRITE", session_id=session_id
        )
    )

    prompt_tokens = 0
    completion_tokens = 0
    try:
        result = caller(messages)
    except Exception as exc:  # noqa: BLE001 - 改写失败不能影响主流程
        logger.warning("追问改写 LLM 调用异常，静默降级回退原问题：%s", exc)
        return RewriteResult(
            is_followup=True,
            standalone_question=raw,
            keep_prev_tables=False,
            rewritten=False,
            skipped_reason="llm_failed",
        )

    prompt_tokens = int(getattr(result, "prompt_tokens", 0) or 0)
    completion_tokens = int(getattr(result, "completion_tokens", 0) or 0)
    if not result.ok:
        logger.warning(
            "追问改写 LLM 调用失败，静默降级回退原问题：%s", result.error or "unknown error"
        )
        return RewriteResult(
            is_followup=True,
            standalone_question=raw,
            keep_prev_tables=False,
            rewritten=False,
            skipped_reason="llm_failed",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

    try:
        parsed = parse_json_object(result.content)
    except Exception:  # noqa: BLE001 - 解析异常同样静默降级
        logger.warning("追问改写 JSON 解析异常，静默降级回退原问题", exc_info=True)
        parsed = None
    if parsed is None:
        logger.warning("追问改写输出不是合法 JSON，静默降级回退原问题")
        return RewriteResult(
            is_followup=True,
            standalone_question=raw,
            keep_prev_tables=False,
            rewritten=False,
            skipped_reason="parse_failed",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

    is_followup = bool(parsed.get("is_followup", True))
    keep_prev_tables = (
        bool(parsed.get("keep_prev_tables", False)) if is_followup else False
    )
    candidate = str(parsed.get("standalone_question") or "").strip()[:1000]
    if not is_followup:
        standalone = raw
        rewritten = False
    else:
        standalone = candidate or raw
        rewritten = standalone != raw

    return RewriteResult(
        is_followup=is_followup,
        standalone_question=standalone,
        keep_prev_tables=keep_prev_tables,
        rewritten=rewritten,
        skipped_reason=None,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )
