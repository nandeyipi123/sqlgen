"""多轮追问 Query Rewrite（方案 A）与关闭前台「存为范例」接口的单元测试。

核心逻辑尽量纯 mock，不依赖外部网络/MySQL，可用 `--noconftest` 离线验证。
"""

import json
from datetime import datetime
from types import SimpleNamespace

import pytest

from app.api import chat
from app.core.errors import BizError
from app.services import orchestrator, prompt_builder, query_rewrite
from app.services.llm_client import LlmResult


# ---------- 1. 首轮（history 为空）不触发改写 ----------
def test_rewrite_skips_when_history_empty():
    calls: list[list[dict]] = []

    def fake_caller(messages):
        calls.append(messages)
        return LlmResult(content="{}", ok=True)

    result = query_rewrite.rewrite_followup("查询欠费用户", [], llm_caller=fake_caller)

    assert calls == [], "首轮零开销，不应调用大模型"
    assert result.is_followup is False
    assert result.standalone_question == "查询欠费用户"
    assert result.keep_prev_tables is False
    assert result.rewritten is False
    assert result.skipped_reason == "no_history"


# ---------- 2. 开关关闭时跳过改写 ----------
def test_rewrite_skips_when_disabled(monkeypatch):
    monkeypatch.setattr(query_rewrite.settings, "enable_query_rewrite", False)
    calls: list[list[dict]] = []
    history = [{"question": "上一轮问题", "sql": "SELECT 1", "tables": []}]

    result = query_rewrite.rewrite_followup(
        "再加一列台区名称",
        history,
        llm_caller=lambda messages: calls.append(messages) or LlmResult(ok=True),
    )

    assert calls == [], "开关关闭时不应调用大模型"
    assert result.is_followup is True
    assert result.standalone_question == "再加一列台区名称"
    assert result.keep_prev_tables is False
    assert result.rewritten is False
    assert result.skipped_reason == "disabled"


# ---------- 3. 快路径：自包含新问题不调大模型 ----------
def test_rewrite_fast_path_self_contained():
    question = "请查询组织编号 5100150 下的用户清单，包括列：户号、户名、欠费金额"
    history = [
        {
            "question": "查询组织编号 5100102 下的欠费用户，包括列：户号、欠费金额",
            "sql": "SELECT khbh, qfje FROM c_ysdf LIMIT 5",
            "tables": ["c_ysdf"],
        }
    ]

    assert query_rewrite.looks_self_contained_new_question(question) is True

    def forbidden_caller(messages):
        raise AssertionError("快路径不应调用大模型")

    result = query_rewrite.rewrite_followup(
        question, history, llm_caller=forbidden_caller
    )

    assert result.is_followup is False
    assert result.standalone_question == question
    assert result.keep_prev_tables is False
    assert result.rewritten is False
    assert result.skipped_reason == "self_contained"


# ---------- 4. 含追问词触发 REWRITE LLM 调用并返回完整改写 ----------
def test_rewrite_followup_calls_rewrite_llm(monkeypatch):
    history = [
        {
            "question": "查询组织编号 5100150 下的用户清单，包括：户号、户名",
            "sql": "SELECT khbh, khmc FROM c_khxx LIMIT 5",
            "tables": ["c_khxx"],
        }
    ]
    rewritten = "查询组织编号 5120120 下的用户清单，包括：户号、户名、台区名称"
    calls: list[dict] = []

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        calls.append(
            {
                "messages": messages,
                "json_mode": json_mode,
                "call_type": call_type,
                "session_id": session_id,
            }
        )
        return LlmResult(
            content=json.dumps(
                {
                    "is_followup": True,
                    "standalone_question": rewritten,
                    "keep_prev_tables": True,
                },
                ensure_ascii=False,
            ),
            prompt_tokens=30,
            completion_tokens=20,
            elapsed_ms=5,
            ok=True,
            model="fake",
        )

    monkeypatch.setattr(query_rewrite.llm_client, "chat", fake_chat)

    result = query_rewrite.rewrite_followup(
        "换成 5120120，再加一列台区",
        history,
        session_id=42,
    )

    assert len(calls) == 1
    assert calls[0]["call_type"] == "REWRITE"
    assert calls[0]["json_mode"] is True
    assert calls[0]["session_id"] == 42
    joined = " ".join(message["content"] for message in calls[0]["messages"])
    assert "json" in joined.lower()
    assert "查询组织编号 5100150 下的用户清单" in joined
    assert "SELECT khbh, khmc FROM c_khxx LIMIT 5" in joined
    assert "换成 5120120，再加一列台区" in joined

    assert result.is_followup is True
    assert result.standalone_question == rewritten
    assert result.keep_prev_tables is True
    assert result.rewritten is True
    assert result.skipped_reason is None
    assert result.prompt_tokens == 30
    assert result.completion_tokens == 20


# ---------- 5. LLM 判定为无关新话题 ----------
def test_rewrite_llm_returns_not_followup():
    history = [{"question": "旧问题", "sql": "SELECT 1", "tables": []}]
    question = "查询今天的天气"

    def fake_caller(messages):
        return LlmResult(
            content=json.dumps(
                {
                    "is_followup": False,
                    "standalone_question": "被模型擅自改写的内容",
                    "keep_prev_tables": True,
                },
                ensure_ascii=False,
            ),
            prompt_tokens=10,
            completion_tokens=4,
            ok=True,
        )

    result = query_rewrite.rewrite_followup(question, history, llm_caller=fake_caller)

    assert result.is_followup is False
    assert result.standalone_question == question
    assert result.keep_prev_tables is False
    assert result.rewritten is False
    assert result.prompt_tokens == 10
    assert result.completion_tokens == 4


# ---------- 6. LLM 失败 / 非法 JSON 静默降级 ----------
def test_rewrite_llm_failure_degrades_silently():
    history = [{"question": "旧问题", "sql": "SELECT 1", "tables": []}]
    question = "把销户的去掉"

    result = query_rewrite.rewrite_followup(
        question,
        history,
        llm_caller=lambda messages: LlmResult(
            ok=False, error="network down", prompt_tokens=12, completion_tokens=3
        ),
    )
    assert result.is_followup is True
    assert result.standalone_question == question
    assert result.keep_prev_tables is False
    assert result.rewritten is False
    assert result.skipped_reason == "llm_failed"
    assert result.prompt_tokens == 12
    assert result.completion_tokens == 3

    def raising_caller(messages):
        raise RuntimeError("boom")

    raised_result = query_rewrite.rewrite_followup(
        question, history, llm_caller=raising_caller
    )
    assert raised_result.skipped_reason == "llm_failed"
    assert raised_result.standalone_question == question
    assert raised_result.prompt_tokens == 0
    assert raised_result.completion_tokens == 0


def test_rewrite_invalid_json_degrades_silently():
    history = [{"question": "旧问题", "sql": "SELECT 1", "tables": []}]
    question = "把销户的去掉"

    result = query_rewrite.rewrite_followup(
        question,
        history,
        llm_caller=lambda messages: LlmResult(
            content="这不是合法 json",
            prompt_tokens=8,
            completion_tokens=2,
            ok=True,
        ),
    )
    assert result.is_followup is True
    assert result.standalone_question == question
    assert result.keep_prev_tables is False
    assert result.rewritten is False
    assert result.skipped_reason == "parse_failed"
    assert result.prompt_tokens == 8
    assert result.completion_tokens == 2


# ---------- 7. prompt_builder：历史 assistant 合法 JSON / 首轮提示语 ----------
def _mock_prompt_builder_deps(monkeypatch):
    monkeypatch.setattr(
        prompt_builder, "load_template", lambda code, ds_id=None: "SYS:{schema}"
    )
    monkeypatch.setattr(
        prompt_builder, "build_glossary_context", lambda question, ds_id=None: ("", [], [])
    )
    monkeypatch.setattr(
        prompt_builder.schema_context, "build_schema_text", lambda **kwargs: "S"
    )
    monkeypatch.setattr(
        prompt_builder.schema_context, "get_whitelist", lambda ds_id=None: {}
    )
    monkeypatch.setattr(
        prompt_builder.schema_context, "get_tables", lambda ds_id=None: []
    )
    monkeypatch.setattr(
        prompt_builder.example_match, "parse_requested_columns", lambda question: []
    )
    monkeypatch.setattr(
        prompt_builder.example_service, "search", lambda *args, **kwargs: []
    )


def test_prompt_builder_history_assistant_is_json(monkeypatch):
    _mock_prompt_builder_deps(monkeypatch)
    history = [
        {
            "question": "查询组织编号 5100150 下的用户，包括：户号、户名",
            "sql": "SELECT khbh, khmc FROM c_khxx LIMIT 5",
            "tables": ["c_khxx"],
        }
    ]

    build = prompt_builder.build_generate_messages(
        "再加一列台区名称", history=history
    )

    assistant_messages = [m for m in build.messages if m["role"] == "assistant"]
    assert len(assistant_messages) == 1
    parsed = json.loads(assistant_messages[0]["content"])
    assert parsed == {
        "sql": "SELECT khbh, khmc FROM c_khxx LIMIT 5",
        "tables": ["c_khxx"],
    }
    last_user = build.messages[-1]
    assert last_user["role"] == "user"
    assert "再加一列台区名称" in last_user["content"]
    assert "追问微调" in last_user["content"]


def test_prompt_builder_first_round_has_no_followup_hint(monkeypatch):
    _mock_prompt_builder_deps(monkeypatch)

    build = prompt_builder.build_generate_messages("查询客户欠费清单")

    assert build.messages[-1] == {"role": "user", "content": "查询客户欠费清单"}
    assert "追问微调" not in build.messages[-1]["content"]


# ---------- 8. 方案 A 端到端 mock 编排测试 ----------
def test_orchestrator_query_rewrite_end_to_end(monkeypatch):
    monkeypatch.setattr(query_rewrite.settings, "enable_query_rewrite", True)
    monkeypatch.setattr(orchestrator.llm_client, "ensure_budget", lambda: None)
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "OFF")
    monkeypatch.setattr(orchestrator.example_service, "increment_usage", lambda ids: None)
    monkeypatch.setattr(
        orchestrator.schema_context, "get_tables", lambda ds_id=None: []
    )
    monkeypatch.setattr(
        orchestrator.schema_context,
        "get_whitelist",
        lambda ds_id=None: {"c_khxx": {"khbh", "khmc"}},
    )

    raw_question = "再加一列台区名称"
    effective = "查询组织编号 5100150 下的用户清单，包括：户号、户名、台区名称"
    history = [
        {
            "question": "查询组织编号 5100150 下的用户清单，包括：户号、户名",
            "sql": "SELECT khbh, khmc FROM c_khxx LIMIT 5",
            "tables": ["c_khxx"],
        }
    ]
    created_at = datetime(2026, 1, 1, 12, 0, 0)

    monkeypatch.setattr(
        orchestrator,
        "_prepare_messages",
        lambda session_id, question, operator, ds_id=None: (101, 202, created_at, 1),
    )
    monkeypatch.setattr(
        orchestrator,
        "_load_history",
        lambda session_id, current_message_id: list(history),
    )

    saved: dict = {}

    def fake_save(message_id, session_id, question, state, elapsed_ms):
        saved["message_id"] = message_id
        saved["session_id"] = session_id
        saved["question"] = question
        saved["assumptions"] = list(state.get("assumptions") or [])
        saved["state"] = dict(state)

    monkeypatch.setattr(orchestrator, "_save_assistant_message", fake_save)

    llm_calls: list[dict] = []

    def fake_call_llm(messages, call_type, session_id, deadline):
        llm_calls.append({"call_type": call_type, "messages": messages})
        if call_type == "REWRITE":
            content = json.dumps(
                {
                    "is_followup": True,
                    "standalone_question": effective,
                    "keep_prev_tables": True,
                },
                ensure_ascii=False,
            )
            return LlmResult(
                content=content, prompt_tokens=11, completion_tokens=5, ok=True
            )
        content = json.dumps(
            {
                "sql": "SELECT khbh, khmc, tgmc FROM c_khxx LIMIT 5",
                "explain": "测试解释",
                "assumptions": ["原假设"],
                "tables": ["c_khxx"],
                "confidence": 0.9,
            },
            ensure_ascii=False,
        )
        return LlmResult(
            content=content, prompt_tokens=50, completion_tokens=10, ok=True
        )

    monkeypatch.setattr(orchestrator, "_call_llm", fake_call_llm)

    build_calls: list[dict] = []

    def fake_build(question, history=None, ds_id=None, plan_tables=None, prev_tables=None):
        build_calls.append(
            {
                "question": question,
                "history": history,
                "ds_id": ds_id,
                "plan_tables": plan_tables,
                "prev_tables": prev_tables,
            }
        )
        return prompt_builder.PromptBuildResult(
            messages=[
                {"role": "system", "content": "S"},
                {"role": "user", "content": "Q"},
            ],
            schema_text="### c_khxx\n| khbh | 户号 | varchar(32) |",
            glossary_text="",
            examples_text="",
            examples=[],
            token_estimate=10,
            requested_columns=[],
            matched_examples=[],
            missing_columns=[],
        )

    monkeypatch.setattr(
        orchestrator.prompt_builder, "build_generate_messages", fake_build
    )

    parse_calls: list[str] = []

    def fake_parse(question):
        parse_calls.append(question)
        return []

    monkeypatch.setattr(
        orchestrator.example_match, "parse_requested_columns", fake_parse
    )

    guard_questions: list[str] = []

    def fake_guard(
        sql,
        whitelist=None,
        question=None,
        requested_columns=None,
        strict_standard=False,
        ds_id=None,
    ):
        guard_questions.append(question)
        return SimpleNamespace(
            ok=True, tables=["c_khxx"], warnings=[], errors=[], null_columns=[]
        )

    monkeypatch.setattr(orchestrator.sql_guard, "check", fake_guard)

    events = list(orchestrator.run(101, raw_question, "多轮测试员"))
    result = next(event.data["message"] for event in events if event.event == "result")
    errors = [event.data for event in events if event.event == "error"]

    assert errors == []
    assert any(
        event.event == "stage"
        and event.data.get("stage") == "RECALL"
        and "结合上下文" in event.data.get("msg", "")
        for event in events
    )
    assert [call["call_type"] for call in llm_calls] == ["REWRITE", "GENERATE"]

    assert build_calls[0]["question"] == effective
    assert build_calls[0]["history"] == history
    assert build_calls[0]["prev_tables"] == ["c_khxx"]
    assert parse_calls and all(question == effective for question in parse_calls)
    assert guard_questions == [effective]

    expected_note = "根据追问「再加一列台区名称」，已结合上下文补全完整需求"
    assert saved["message_id"] == 202
    assert saved["session_id"] == 101
    assert saved["question"] == effective
    assert saved["assumptions"][0] == expected_note
    assert "原假设" in saved["assumptions"]
    assert saved["state"]["prompt_tokens"] == 61
    assert saved["state"]["completion_tokens"] == 15

    assert result["question"] == effective
    assert result["rawQuestion"] == raw_question
    assert result["assumptions"][0] == expected_note


# ---------- 9. 前台普通用户「存为范例」接口返回 403 ----------
def test_save_example_endpoint_forbidden_for_normal_user():
    user = SimpleNamespace(name="普通用户")
    with pytest.raises(BizError) as exc_info:
        chat.save_example(1, chat.SaveExampleRequest(), user)
    assert exc_info.value.code == 403
    assert exc_info.value.http_status == 403
    assert "标记待优化" in exc_info.value.msg


def test_build_rewrite_messages_keeps_long_sql_up_to_4000_chars():
    long_sql = "SELECT " + ("a.col1, " * 220) + "a.cons_no FROM m_c_cons a WHERE a.status_code <> '9' ORDER BY a.cons_no"
    assert 1500 < len(long_sql) < 4000
    messages = query_rewrite.build_rewrite_messages(
        "去掉销户过滤",
        [{"question": "查台账", "tables": ["m_c_cons"], "sql": long_sql}],
    )
    user_content = messages[1]["content"]
    assert "WHERE a.status_code <> '9' ORDER BY a.cons_no" in user_content

    over_sql = "SELECT " + ("x" * 4500) + " TAIL_SHOULD_TRUNCATE"
    messages_over = query_rewrite.build_rewrite_messages(
        "加一列",
        [{"question": "超长SQL", "tables": ["m_c_cons"], "sql": over_sql}],
    )
    assert "TAIL_SHOULD_TRUNCATE" not in messages_over[1]["content"]
