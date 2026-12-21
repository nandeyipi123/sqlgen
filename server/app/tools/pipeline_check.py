"""流水线自检脚本：真实调用大模型，跑完整链路并打印 SSE 事件。

用法（在 server/ 目录执行）：

    # 真实提问（会消耗 token）
    uv run python -m app.tools.pipeline_check "上个月城东供电所的欠费客户清单"

    # 幻觉字段自动修复演示（LLM 用固定假数据，其余环节真实：真校验 + 真试跑）
    uv run python -m app.tools.pipeline_check --repair-demo

    # 一次问多个问题
    uv run python -m app.tools.pipeline_check "问题1" "问题2"
"""

import argparse
import json
import sys

from app.services import schema_context
from app.services.exec_verifier import verify  # noqa: F401  仅用于确认可用
from app.services.llm_client import LlmResult
from app.services.orchestrator import run
from app.services.llm_json import normalize_llm_sql_json  # noqa: F401


def _setup_utf8() -> None:
    """Windows 控制台默认 GBK，中文会乱码；这里强制 UTF-8。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def _print_event(event) -> None:
    """打印单个事件（阶段事件一行，结果事件完整 JSON）。"""
    if event.event == "stage":
        data = event.data
        print(f"[stage] {data['stage']:<10} {data['msg']}  sessionId={data.get('sessionId')} "
              f"messageId={data.get('messageId')}")
    elif event.event == "error":
        print(f"[error] code={event.data.get('code')} retryable={event.data.get('retryable')} "
              f"msg={event.data.get('msg')}")
    else:
        message = event.data.get("message") or {}
        print("[result]")
        print(json.dumps(message, ensure_ascii=False, indent=2))


def _run_question(question: str, operator: str) -> dict | None:
    """跑一个问题，打印事件，返回最终 message（失败返回 None）。"""
    print(f"\n===== 问题：{question} =====")
    message = None
    for event in run(None, question, operator):
        _print_event(event)
        if event.event == "result":
            message = event.data.get("message")
    if message:
        print(
            f"[summary] execStatus={message['execStatus']} rowCount={message['rowCount']} "
            f"repairRounds={message['repairRounds']} elapsedMs={message['elapsedMs']}"
        )
    return message


def _install_fake_llm_for_repair_demo() -> None:
    """把 LLM 换成"第一次给幻觉字段、第二次给正确 SQL"的假实现。

    除大模型外的环节（sql_guard 校验、exec_verifier 真实试跑、落库）都是真的，
    用来稳定复现"校验失败 → 回灌修复 → 试跑成功"。
    """
    first_content = json.dumps(
        {
            "sql": "SELECT a.khbh AS 客户编号, a.khmc AS 客户名称, a.dfje AS 欠费金额 "
                   "FROM c_khxx a WHERE a.gds = 'YC'",
            "explain": "查询城东供电所客户及其欠费金额（故意写一个不存在的字段 dfje）",
            "assumptions": ["测试场景：dfje 是幻觉字段"],
            "tables": ["c_khxx"],
            "confidence": 0.9,
        },
        ensure_ascii=False,
    )
    second_content = json.dumps(
        {
            "sql": "SELECT c.khbh AS 客户编号, c.khmc AS 客户名称, s.qfje AS 欠费金额 "
                   "FROM c_khxx c JOIN c_ysdf s ON c.khbh = s.khbh "
                   "WHERE c.gds = 'YC' AND s.qfje > 0 LIMIT 100",
            "explain": "修复：改用应收电费表的 qfje（欠费金额）字段",
            "assumptions": ["欠费指 qfje > 0"],
            "tables": ["c_khxx", "c_ysdf"],
            "confidence": 0.95,
        },
        ensure_ascii=False,
    )
    calls = {"count": 0}

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        calls["count"] += 1
        content = first_content if calls["count"] == 1 else second_content
        print(f"[fake-llm] 第 {calls['count']} 次调用（{call_type}）返回固定内容，"
              f"前 60 字：{content[:60]}...")
        return LlmResult(
            content=content,
            prompt_tokens=800,
            completion_tokens=120,
            elapsed_ms=50,
            ok=True,
            model="fake-llm",
        )

    import app.services.orchestrator as orchestrator_module

    orchestrator_module.llm_client.chat = fake_chat  # type: ignore[method-assign]


def main() -> int:
    _setup_utf8()
    parser = argparse.ArgumentParser(description="SQLGen 生成流水线自检")
    parser.add_argument("questions", nargs="*", help="要问的问题（可写多个）")
    parser.add_argument("--operator", default="自检脚本", help="使用人姓名")
    parser.add_argument(
        "--repair-demo",
        action="store_true",
        help="幻觉字段自动修复演示（LLM 用固定假数据，其它环节真实）",
    )
    args = parser.parse_args()

    schema_context.schema_context.refresh()

    if args.repair_demo:
        _install_fake_llm_for_repair_demo()
        question = "上个月城东供电所的欠费客户清单"
        message = _run_question(question, args.operator)
        ok = bool(message and message["execStatus"] == "OK" and message["repairRounds"] >= 1)
        print(f"\n修复演示结论：{'通过 ✅' if ok else '未通过 ❌'}")
        return 0 if ok else 1

    questions = args.questions or ["上个月城东供电所的欠费客户清单"]
    results = [_run_question(question, args.operator) for question in questions]
    return 0 if all(message is not None for message in results) else 1


if __name__ == "__main__":
    sys.exit(main())
