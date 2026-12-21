"""DeepSeek 大模型客户端：httpx 同步直连，不引 LangChain 之类的重框架。

行为约定（docs/02 §4.2）：
- POST {base_url}/chat/completions，model 默认 deepseek-chat
- temperature=0、max_tokens 默认 8192（LLM_MAX_OUTPUT_TOKENS 可配；太小会导致 JSON 被截断）
- json_mode=True 时加 response_format={"type":"json_object"}（prompt 内必须含 "json" 字样）
- 超时 60 秒；429/5xx 重试 2 次，退避 1s、2s
- 每次调用写 t_llm_call_log
- 当日累计 tokens 超过 dailyTokenBudget 时抛 BudgetExceededError
"""

import json
import logging
import time
from dataclasses import dataclass

import httpx
from sqlalchemy import func, select

from app.core import app_config
from app.core.config import settings
from app.core.db import PlatformSession
from app.core.errors import BudgetExceededError
from app.core.time_utils import today_start
from app.models import LlmCallLog

logger = logging.getLogger(__name__)

# 未配置 API Key 时统一用这句提示（docs/04 §7）
NO_API_KEY_MSG = "未配置大模型 API Key，请联系管理员设置环境变量 DEEPSEEK_API_KEY"


@dataclass
class LlmResult:
    """一次大模型调用的结果。"""

    content: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    elapsed_ms: int = 0
    ok: bool = False
    error: str | None = None
    # 服务端实际返回的模型名（可能和请求的 model 不同，例如请求 deepseek-chat、实际返回 deepseek-flash）
    model: str = ""
    # 结束原因：stop=正常结束，length=达到 max_tokens 被截断
    finish_reason: str = ""

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def truncated(self) -> bool:
        """本次输出是否因达到 max_tokens 被截断。"""
        return self.finish_reason == "length"


def estimate_cost(prompt_tokens: int, completion_tokens: int) -> float:
    """按 .env 里的单价估算费用（元），只用于统计展示。"""
    cost = (
        prompt_tokens / 1_000_000 * settings.llm_input_price_per_million
        + completion_tokens / 1_000_000 * settings.llm_output_price_per_million
    )
    return round(cost, 6)


def _build_http_client() -> httpx.Client:
    """创建默认 HTTP 客户端。

    某些本地/CI 环境会注入 SOCKS 代理（ALL_PROXY 等）但没装 socksio，
    或 NO_PROXY 含 `[::1]` 导致 httpx 解析代理配置失败（ImportError / InvalidURL），
    httpx 在构造 Client 时就会抛错，导致整个后端无法启动。
    这种情况回退为“忽略代理环境变量、直连”，不影响正常代理环境。
    """
    try:
        return httpx.Client()
    except (ImportError, httpx.InvalidURL, ValueError) as exc:
        logger.warning("系统代理配置不可用（%s），已忽略代理环境变量，改为直连", exc)
        return httpx.Client(trust_env=False)


class LlmClient:
    """同步的 DeepSeek 客户端（一个实例全局复用）。"""

    def __init__(self, http_client: httpx.Client | None = None):
        # 允许外部注入 httpx.Client，单元测试时方便替换
        self._http = http_client or _build_http_client()

    # ---------- 对外主方法 ----------
    def chat(
        self,
        messages: list[dict],
        json_mode: bool = True,
        call_type: str = "GENERATE",
        session_id: int | None = None,
    ) -> LlmResult:
        """调用大模型。失败不抛异常（除预算超限外），统一通过返回值表达。

        参数：
            messages: OpenAI 风格的消息列表，如 [{"role":"user","content":"..."}]
            json_mode: 是否要求模型输出 JSON
            call_type: 调用类型，写入日志：GENERATE/REPAIR/NAMING/...
            session_id: 关联的会话 id（可空）
        """
        started = time.perf_counter()

        # 1) 未配置 Key：直接返回明确错误，不发请求
        if not settings.llm_configured:
            return LlmResult(ok=False, error=NO_API_KEY_MSG, elapsed_ms=0)

        # 2) 读取当前配置（数据库优先，.env 兜底）
        config = app_config.load_app_config()
        model = config.get("llm_model") or settings.llm_model
        base_url = config.get("llm_base_url") or settings.llm_base_url
        budget = _parse_int(config.get("daily_token_budget"), settings.daily_token_budget)

        # 3) 日预算检查：超了直接抛，让接口层返回 429 语义
        self._check_budget(budget)

        payload: dict = {
            "model": model,
            "messages": messages,
            "temperature": 0.0,
            # 可配置：太小会把 JSON 截断（2026-11-23 线上 2048 截断事故）
            "max_tokens": settings.llm_max_output_tokens,
        }
        if json_mode:
            # DeepSeek 的 JSON 模式要求 prompt 内出现 "json" 字样，由调用方保证
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {settings.deepseek_api_key.strip()}",
            "Content-Type": "application/json",
        }

        # 4) 发请求 + 重试（429/5xx/网络错误）
        body: dict | None = None
        last_error = ""
        for attempt in range(settings.llm_max_retries + 1):
            try:
                response = self._http.post(
                    base_url.rstrip("/") + "/chat/completions",
                    json=payload,
                    headers=headers,
                    timeout=settings.llm_timeout_seconds,
                )
            except httpx.TimeoutException:
                last_error = f"大模型请求超时（{settings.llm_timeout_seconds} 秒）"
            except httpx.HTTPError as exc:
                last_error = f"大模型请求失败：{exc}"
            else:
                if response.status_code == 200:
                    try:
                        body = response.json()
                    except ValueError:
                        last_error = "大模型返回的不是合法 JSON"
                    else:
                        break
                else:
                    # 截断响应体，避免日志过长
                    last_error = (
                        f"大模型返回错误（HTTP {response.status_code}）：{response.text[:200]}"
                    )
                    # 4xx（429 除外）重试也没用，直接退出循环
                    if response.status_code != 429 and response.status_code < 500:
                        break

            # 还有重试机会就等一会儿再试（退避 1s、2s）
            if attempt < settings.llm_max_retries:
                delay = float(attempt + 1)
                logger.warning("%s，%s 秒后重试", last_error, delay)
                time.sleep(delay)

        elapsed_ms = int((time.perf_counter() - started) * 1000)

        # 5) 组装结果
        if body is None:
            result = LlmResult(ok=False, error=last_error or "大模型调用失败", elapsed_ms=elapsed_ms)
        else:
            result = _parse_success_body(body, elapsed_ms, model)
            if not result.ok:
                last_error = result.error or ""

        # 6) 写调用日志（失败不影响本次返回）；model 记录服务端实际返回的名字
        self._write_log(
            call_type=call_type,
            model=result.model or model,
            result=result,
            session_id=session_id,
        )
        return result

    # ---------- 预算 ----------
    def get_daily_budget(self) -> int:
        """当前生效的日 token 预算（数据库优先）。"""
        config = app_config.load_app_config()
        return _parse_int(config.get("daily_token_budget"), settings.daily_token_budget)

    def ensure_budget(self) -> None:
        """预算预检：超了抛 BudgetExceededError（用于"超预算不建会话"）。"""
        self._check_budget(self.get_daily_budget())

    def _check_budget(self, budget: int) -> None:
        """当日累计 tokens 达到预算就抛 BudgetExceededError。"""
        if budget <= 0:
            return
        try:
            with PlatformSession() as db:
                used = db.execute(
                    select(func.coalesce(func.sum(LlmCallLog.total_tokens), 0)).where(
                        LlmCallLog.created_at >= today_start()
                    )
                ).scalar_one()
        except Exception:  # noqa: BLE001 - 统计失败时放行，避免因日志表问题阻塞业务
            logger.warning("查询当日 token 用量失败，本次放行", exc_info=True)
            return
        if int(used) >= budget:
            raise BudgetExceededError(int(used), budget)

    def _write_log(
        self,
        call_type: str,
        model: str,
        result: LlmResult,
        session_id: int | None,
    ) -> None:
        """把本次调用写入 t_llm_call_log。"""
        try:
            with PlatformSession() as db:
                error_msg = result.error
                if not error_msg and result.truncated:
                    error_msg = "输出被截断（finish_reason=length）"
                db.add(
                    LlmCallLog(
                        session_id=session_id,
                        call_type=call_type,
                        model=model,
                        prompt_tokens=result.prompt_tokens,
                        completion_tokens=result.completion_tokens,
                        total_tokens=result.total_tokens,
                        cost=estimate_cost(result.prompt_tokens, result.completion_tokens),
                        elapsed_ms=result.elapsed_ms,
                        ok=1 if result.ok else 0,
                        # 失败原因截断到 512 字（列宽限制）
                        error_msg=error_msg[:512] if error_msg else None,
                    )
                )
                db.commit()
        except Exception:  # noqa: BLE001 - 日志写失败不能影响主流程
            logger.exception("写入 LLM 调用日志失败（不影响本次调用结果）")


def _parse_int(raw: str | None, default: int) -> int:
    """把配置表里的字符串转成整数，转不了用默认值。"""
    try:
        return int(raw) if raw is not None else default
    except (TypeError, ValueError):
        return default


def _parse_success_body(body: dict, elapsed_ms: int, requested_model: str) -> LlmResult:
    """从 DeepSeek 的响应体里取出内容、token 用量与实际模型名。"""
    choices = body.get("choices") or []
    if not choices:
        return LlmResult(
            ok=False, error="大模型返回缺少 choices 字段", elapsed_ms=elapsed_ms, model=requested_model
        )

    message = choices[0].get("message") or {}
    content = message.get("content") or ""
    if not content.strip():
        return LlmResult(
            ok=False, error="大模型返回内容为空", elapsed_ms=elapsed_ms, model=requested_model
        )

    usage = body.get("usage") or {}
    result = LlmResult(
        content=content,
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        elapsed_ms=elapsed_ms,
        ok=True,
        error=None,
        # 服务端可能做别名映射（如 deepseek-chat -> deepseek-flash），记录真实的那个
        model=str(body.get("model") or requested_model),
        finish_reason=str(choices[0].get("finish_reason") or ""),
    )
    if result.truncated:
        logger.warning(
            "模型输出被截断：completion=%s, max_tokens=%s",
            result.completion_tokens,
            settings.llm_max_output_tokens,
        )
    return result


# 全局单例：其它模块直接 from app.services.llm_client import llm_client
llm_client = LlmClient()
