"""大模型客户端测试：用 mock 的 HTTP 响应，不真实调用 DeepSeek。

覆盖：未配置 Key、正常返回、429 重试、401 不重试、空内容当失败。
"""

from unittest.mock import MagicMock

import httpx
import pytest

from app.core.config import settings
from app.services.llm_client import NO_API_KEY_MSG, LlmClient


def _response(status_code: int, payload: dict | None = None, text: str = "error") -> MagicMock:
    """造一个假的 httpx.Response。"""
    response = MagicMock(spec=httpx.Response)
    response.status_code = status_code
    response.json.return_value = payload or {}
    response.text = text
    return response


def _success_payload(content: str = '{"sql": "SELECT 1"}') -> dict:
    return {
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150},
    }


@pytest.fixture()
def configured(monkeypatch):
    """假装已配置 API Key，并让重试不真的 sleep。"""
    monkeypatch.setattr(settings, "deepseek_api_key", "sk-test-key")
    monkeypatch.setattr("app.services.llm_client.time.sleep", lambda _seconds: None)


def test_not_configured_returns_error_without_http(monkeypatch):
    """未配置 Key：直接返回明确错误，不发任何请求。"""
    monkeypatch.setattr(settings, "deepseek_api_key", "")
    http = MagicMock()

    result = LlmClient(http_client=http).chat([{"role": "user", "content": "你好"}])

    assert result.ok is False
    assert result.error == NO_API_KEY_MSG
    http.post.assert_not_called()


def test_success_parses_content_and_tokens(configured):
    """正常返回：解析内容、token 数，且请求体符合约定。"""
    http = MagicMock()
    http.post.return_value = _response(200, _success_payload())

    result = LlmClient(http_client=http).chat(
        [{"role": "user", "content": "请输出 json"}], json_mode=True
    )

    assert result.ok is True
    assert result.content == '{"sql": "SELECT 1"}'
    assert result.prompt_tokens == 120
    assert result.completion_tokens == 30
    assert result.total_tokens == 150

    kwargs = http.post.call_args.kwargs
    assert kwargs["json"]["response_format"] == {"type": "json_object"}
    assert kwargs["json"]["temperature"] == 0.0
    assert kwargs["json"]["max_tokens"] == settings.llm_max_output_tokens
    assert kwargs["timeout"] == settings.llm_timeout_seconds
    assert kwargs["headers"]["Authorization"] == "Bearer sk-test-key"


def test_retry_then_success_on_429(configured):
    """第一次 429，第二次成功：只发 2 次请求，最终成功。"""
    http = MagicMock()
    http.post.side_effect = [
        _response(429, text="rate limit"),
        _response(200, _success_payload("ok")),
    ]

    result = LlmClient(http_client=http).chat([{"role": "user", "content": "hi"}])

    assert result.ok is True
    assert http.post.call_count == 2


def test_4xx_is_not_retried(configured):
    """401 这类 4xx 重试没意义：只发 1 次，直接失败。"""
    http = MagicMock()
    http.post.return_value = _response(401, text="unauthorized")

    result = LlmClient(http_client=http).chat([{"role": "user", "content": "hi"}])

    assert result.ok is False
    assert http.post.call_count == 1
    assert "HTTP 401" in (result.error or "")


def test_empty_content_is_treated_as_failure(configured):
    """模型返回空内容：当成失败，避免上层拿到空 SQL。"""
    http = MagicMock()
    http.post.return_value = _response(
        200, {"choices": [{"message": {"content": ""}}], "usage": {}}
    )

    result = LlmClient(http_client=http).chat([{"role": "user", "content": "hi"}])

    assert result.ok is False
    assert "为空" in (result.error or "")


def test_default_client_falls_back_when_socks_proxy_missing(monkeypatch):
    """环境注入了 SOCKS 代理但没装 socksio 时，回退直连而不是让后端起不来。"""
    calls: list[dict] = []

    def fake_client(**kwargs):
        calls.append(kwargs)
        if "trust_env" not in kwargs:
            raise ImportError("Using SOCKS proxy, but the 'socksio' package is not installed")
        return MagicMock()

    monkeypatch.setattr("app.services.llm_client.httpx.Client", fake_client)

    LlmClient()

    assert len(calls) == 2
    assert calls[0] == {}
    assert calls[1]["trust_env"] is False


def test_default_client_falls_back_on_invalid_no_proxy(monkeypatch):
    """NO_PROXY 含 [::1] 时 httpx 构造抛 InvalidURL，也应回退直连而不是后端起不来。"""
    calls: list[dict] = []

    def fake_client(**kwargs):
        calls.append(kwargs)
        if "trust_env" not in kwargs:
            raise httpx.InvalidURL("Invalid port: ':1]'")
        return MagicMock()

    monkeypatch.setattr("app.services.llm_client.httpx.Client", fake_client)

    LlmClient()

    assert len(calls) == 2
    assert calls[1]["trust_env"] is False
