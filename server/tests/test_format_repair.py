"""M24：模型输出截断的修复（max_tokens 8192 + 格式修复重试 + 失败落库）。"""

import json
from unittest.mock import MagicMock

import httpx
import pytest
from sqlalchemy import delete

from app.core.config import settings
from app.core.db import PlatformSession
from app.models import ChatMessage, ChatSession
from app.services import orchestrator
from app.services.llm_client import LlmClient, LlmResult


@pytest.fixture()
def configured(monkeypatch):
    """假装已配置 API Key，并让重试不真的 sleep。"""
    monkeypatch.setattr(settings, "deepseek_api_key", "sk-test-key")
    monkeypatch.setattr("app.services.llm_client.time.sleep", lambda _seconds: None)


def _json_sql(sql: str) -> str:
    return json.dumps(
        {
            "sql": sql,
            "explain": "测试用解释",
            "assumptions": [],
            "tables": [],
            "confidence": 0.9,
        },
        ensure_ascii=False,
    )


def _fake_llm(monkeypatch, results: list[LlmResult]) -> list[dict]:
    """按顺序返回固定的 LlmResult，并记录 call_type / messages。"""
    calls: list[dict] = []

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        calls.append({"messages": messages, "call_type": call_type})
        index = min(len(calls) - 1, len(results) - 1)
        return results[index]

    monkeypatch.setattr(orchestrator.llm_client, "chat", fake_chat)
    return calls


def _truncated(content: str) -> LlmResult:
    return LlmResult(
        content=content,
        prompt_tokens=100,
        completion_tokens=8192,
        elapsed_ms=10,
        ok=True,
        finish_reason="length",
        model="fake-llm",
    )


def _completed(content: str) -> LlmResult:
    return LlmResult(
        content=content,
        prompt_tokens=100,
        completion_tokens=20,
        elapsed_ms=10,
        ok=True,
        finish_reason="stop",
        model="fake-llm",
    )


def _run(question: str, operator: str = "M24测试员", persist: bool = False):
    events = list(orchestrator.run(None, question, operator, persist=persist))
    stages = [event.data["stage"] for event in events if event.event == "stage"]
    result = next(
        (event.data["message"] for event in events if event.event == "result"), None
    )
    errors = [event.data for event in events if event.event == "error"]
    return events, stages, result, errors


def test_truncated_then_repair_success(knowledge_ready, set_exec_verify_mode, monkeypatch):
    set_exec_verify_mode("OFF")
    calls = _fake_llm(
        monkeypatch,
        [
            # 第一次：JSON 被截断（finish_reason=length）
            _truncated('{"sql": "SELECT khbh, khmc FROM c_khxx LIMIT 5"'),
            # 第二次：格式修复后返回完整 JSON
            _completed(_json_sql("SELECT khbh, khmc FROM c_khxx LIMIT 5")),
        ],
    )

    events, stages, result, errors = _run("截断修复成功测试")

    assert errors == []
    assert result is not None
    assert result["sql"] == "SELECT khbh, khmc FROM c_khxx LIMIT 5"
    assert result["repairRounds"] >= 1
    assert result["execStatus"] == "SKIPPED"
    assert len(calls) == 2
    assert calls[0]["call_type"] == "GENERATE"
    assert calls[1]["call_type"] == "FORMAT_REPAIR"
    repair_prompt = calls[1]["messages"][-1]["content"]
    assert "JSON" in repair_prompt and "只输出" in repair_prompt
    # 修复后仍然只输出单行 SQL（不因为格式化提示变成多行）
    assert "\n" not in result["sql"]


def test_double_invalid_repair_fails_and_persists_exec_error(
    knowledge_ready, set_exec_verify_mode, monkeypatch
):
    set_exec_verify_mode("OFF")
    operator = "M24失败落库"
    _fake_llm(
        monkeypatch,
        [
            _truncated('{"sql": "SELECT khbh, khmc FROM c_khxx'),
            _truncated('{"sql": "SELECT khbh, khmc FROM c_khxx'),
        ],
    )

    events, stages, result, errors = _run("两次都非法测试", operator=operator, persist=True)

    assert result is None
    assert errors, "两次都失败必须返回 error 事件"
    error = errors[0]
    assert error["code"] == 500 and error["retryable"] is True
    assert "格式不合法" in error["msg"] and "已自动重试一次" in error["msg"]
    message_id = error["messageId"]
    assert message_id is not None

    try:
        with PlatformSession() as db:
            message = db.get(ChatMessage, message_id)
            assert message is not None
            assert message.exec_status == "ERROR"
            assert not (message.sql_text or "")
            assert "已自动重试一次" in (message.exec_error or "")
            session_id = message.session_id
    finally:
        with PlatformSession() as db:
            db.execute(delete(ChatMessage).where(ChatMessage.id == message_id))
            if session_id:
                db.execute(delete(ChatMessage).where(ChatMessage.session_id == session_id))
                db.execute(delete(ChatSession).where(ChatSession.id == session_id))
            db.commit()


def test_max_tokens_is_8192_from_config(monkeypatch):
    monkeypatch.setattr(settings, "deepseek_api_key", "sk-test-key")
    monkeypatch.setattr("app.services.llm_client.time.sleep", lambda _seconds: None)
    assert settings.llm_max_output_tokens == 8192

    http = MagicMock()
    http.post.return_value = MagicMock(
        status_code=200,
        spec=httpx.Response,
        text="ok",
    )
    http.post.return_value.json.return_value = {
        "choices": [
            {"message": {"content": '{"sql": "SELECT 1"}'}, "finish_reason": "stop"}
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }

    result = LlmClient(http_client=http).chat([{"role": "user", "content": "json"}])

    assert result.ok is True
    assert http.post.call_args.kwargs["json"]["max_tokens"] == 8192
    assert result.finish_reason == "stop"
    assert result.truncated is False


def test_llm_result_truncated_property_and_warning(configured, monkeypatch):
    warnings: list[str] = []
    monkeypatch.setattr(
        "app.services.llm_client.logger.warning",
        lambda message, *args, **kwargs: warnings.append(message % args if args else message),
    )
    http = MagicMock()
    http.post.return_value = MagicMock(
        status_code=200,
        spec=httpx.Response,
        text="ok",
    )
    http.post.return_value.json.return_value = {
        "choices": [
            {"message": {"content": '{"sql": "SELECT 1"'}, "finish_reason": "length"}
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 8192},
    }

    result = LlmClient(http_client=http).chat([{"role": "user", "content": "json"}])

    assert result.ok is True
    assert result.finish_reason == "length"
    assert result.truncated is True
    assert any("模型输出被截断" in item for item in warnings)

    stopped = LlmResult(finish_reason="stop")
    assert stopped.truncated is False


def test_repair_prompt_includes_previous_messages(knowledge_ready, set_exec_verify_mode, monkeypatch):
    """修复请求应基于原 messages + 一条明确要求 JSON 的 user 提示。"""
    set_exec_verify_mode("OFF")
    calls = _fake_llm(
        monkeypatch,
        [
            _truncated("not-json"),
            _completed(_json_sql("SELECT khbh FROM c_khxx LIMIT 5")),
        ],
    )

    _, _, result, errors = _run("修复上下文测试")

    assert errors == []
    assert result is not None
    repair_messages = calls[1]["messages"]
    assert len(repair_messages) >= 2
    joined = " ".join(item["content"] for item in repair_messages)
    # 原题仍在上下文里
    assert "修复上下文测试" in joined
    assert repair_messages[-1]["role"] == "user"
    assert "只输出一个 JSON 对象" in repair_messages[-1]["content"]
