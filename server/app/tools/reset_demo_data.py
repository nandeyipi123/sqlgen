"""演示前清理：清空会话 / 消息 / LLM 调用日志。

用法（在 server/ 目录执行）：

    uv run python -m app.tools.reset_demo_data           # 只显示会删多少，不执行
    uv run python -m app.tools.reset_demo_data --yes     # 真正执行

会清空：t_chat_message、t_chat_session、t_llm_call_log，并把自增 id 重置为 1。
知识库（字典/枚举/口径/范例/提示词）和系统配置**不会**被删除。
"""

import sys

from sqlalchemy import func, select, text

from app.core.db import PlatformSession
from app.models import ChatMessage, ChatSession, LlmCallLog

TABLES = ("t_chat_message", "t_chat_session", "t_llm_call_log")


def _counts() -> dict[str, int]:
    with PlatformSession() as db:
        return {
            "t_chat_message": int(db.execute(select(func.count(ChatMessage.id))).scalar_one()),
            "t_chat_session": int(db.execute(select(func.count(ChatSession.id))).scalar_one()),
            "t_llm_call_log": int(db.execute(select(func.count(LlmCallLog.id))).scalar_one()),
        }


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    yes = "--yes" in sys.argv[1:]
    before = _counts()
    print("将清空以下数据（知识库和系统配置不受影响）：")
    for table in TABLES:
        print(f"  {table}: {before[table]} 行")

    if not yes:
        print("\n这是预览模式，没有删除任何数据。")
        print("确认要清空，请加参数：uv run python -m app.tools.reset_demo_data --yes")
        return 1

    with PlatformSession() as db:
        for table in TABLES:
            db.execute(text(f"DELETE FROM {table}"))
            # 重置自增 id，让演示时的 id 从 1 开始更干净
            db.execute(text(f"ALTER TABLE {table} AUTO_INCREMENT = 1"))
        db.commit()

    after = _counts()
    print("\n清理完成：")
    for table in TABLES:
        print(f"  {table}: {before[table]} -> {after[table]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
