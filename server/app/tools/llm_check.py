"""大模型连通性自检脚本。

用法（在 server/ 目录执行）：
    uv run python -m app.tools.llm_check

行为：
- 未配置 DEEPSEEK_API_KEY：打印明确提示，退出码 0（不当作失败）
- 已配置：发一句"用一句话介绍你自己"，打印模型回复；调用失败退出码 1
"""

import sys

from app.core.config import settings
from app.services.llm_client import llm_client


def _setup_utf8() -> None:
    """Windows 控制台默认 GBK，中文会乱码；这里强制 UTF-8。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def main() -> int:
    """执行自检，返回进程退出码。"""
    _setup_utf8()
    if not settings.llm_configured:
        print("=" * 60)
        print("未配置 DEEPSEEK_API_KEY，大模型功能不可用。")
        print("请二选一：")
        print("  1) 在 server/.env 中填入 DEEPSEEK_API_KEY=sk-xxxx")
        print("  2) 设置系统环境变量 DEEPSEEK_API_KEY")
        print("配置完成后重新执行本脚本即可自检。")
        print("=" * 60)
        return 0

    print("正在调用 DeepSeek ...")
    result = llm_client.chat(
        messages=[{"role": "user", "content": "用一句话介绍你自己"}],
        json_mode=False,
        call_type="SELF_CHECK",
    )

    if result.ok:
        print(f"调用成功（耗时 {result.elapsed_ms} ms，输入 {result.prompt_tokens} tokens，"
              f"输出 {result.completion_tokens} tokens，实际模型 {result.model or '未知'}）")
        print(f"模型回复：{result.content}")
        return 0

    print(f"调用失败：{result.error}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
