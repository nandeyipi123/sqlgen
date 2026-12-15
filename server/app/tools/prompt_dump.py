"""导出「一次问答到底发了什么给大模型」——审计用，只组装 prompt，**不调模型**。

为什么需要它：提示词是系统最需要人工审核的部分（规则对不对、注入的知识有没有泄露业务数据）。
这个工具把 system 正文、历史轮次、当前问题、token 估算、注入了哪些表/口径/范例/组织全部落成
Markdown，便于非开发人员逐字核对。

用法（在 server/ 目录执行）：

    # 1) 导出某个知识库、某个问题的完整输入
    uv run python -m app.tools.prompt_dump --question "2025年6月达州供电公司的欠费客户清单" --ds-id 2 --out ..\\docs\\21-AI输入样本.md

    # 2) 追加第二个样本（同一个文件）
    uv run python -m app.tools.prompt_dump --question "上个月城东供电所的欠费客户清单" --ds-id 1 --append --out ..\\docs\\21-AI输入样本.md

    # 3) 只看数据库里的提示词模板（GENERATE / REPAIR）
    uv run python -m app.tools.prompt_dump --template

注意：这里导出的就是**真实请求体**（除 API Key 外），问题→system→messages 的组装逻辑
与线上完全一致（app/services/prompt_builder.py）。
"""

import argparse
import json
import sys
from pathlib import Path

from app.services import prompt_builder
from app.services.schema_context import schema_context

DEFAULT_OUT = Path(__file__).resolve().parents[3] / "docs" / "21-AI输入样本.md"


def _kb_label(ds_id: int | None) -> str:
    snapshot = schema_context.get_snapshot(ds_id)
    if snapshot is None:
        return f"知识库 {ds_id}（未加载）"
    core = sum(1 for table in snapshot.tables if table.pool_status == 1)
    return f"{snapshot.display_name}（ds_id={snapshot.ds_id}，核心表 {core} 张）"


def _section(question: str, ds_id: int | None) -> str:
    """把一个问题的完整输入渲染成 Markdown 段。"""
    build = prompt_builder.build_generate_messages(question, history=[], ds_id=ds_id)
    messages = build.messages
    system_content = messages[0]["content"] if messages else ""
    history = messages[1:-1] if len(messages) > 2 else []
    final_question = messages[-1]["content"] if messages else question

    injected_tables = build.schema_text.count("\n### ")
    if build.schema_text.startswith("### "):
        injected_tables += 1
    glossary_lines = 0 if build.glossary_text.startswith("（本次未命中") else build.glossary_text.count("\n- ") + 1
    org_rows = max(0, build.orgs_text.count("\n| ") - 1) if build.orgs_text else 0

    lines: list[str] = []
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"## 样本：{question}")
    lines.append("")
    lines.append("| 项 | 值 |")
    lines.append("|---|---|")
    lines.append(f"| 知识库 | {_kb_label(ds_id)} |")
    lines.append(f"| 问题字数 | {len(question)} |")
    lines.append(f"| system 正文字数 | {len(system_content)} |")
    lines.append(f"| 整个请求 token 估算 | ≈ {build.token_estimate}（估算方式 len(text)//2） |")
    lines.append(f"| messages 条数 | {len(messages)}（1 条 system + {len(history)} 条历史 + 1 条当前问题） |")
    lines.append(f"| 注入的表 | {injected_tables} 张 |")
    lines.append(f"| 命中的业务口径 | {glossary_lines} 条 |")
    lines.append(f"| 命中的范例 | {len(build.examples)} 条 |")
    org_note = "M15 起不再注入（用户按标准格式给组织编号，界面可查组织速查）；旧模板兼容值为 %d 行" % org_rows
    lines.append(f"| 注入的组织单位 | {org_note} |")
    lines.append(f"| 是否被裁剪 | {'是：' + '、'.join(build.trimmed) if build.trimmed else '否'} |")
    lines.append("")
    lines.append("### system 正文（原样，即模型看到的全部规则 + 知识）")
    lines.append("")
    lines.append("```text")
    lines.append(system_content)
    lines.append("```")
    lines.append("")
    if history:
        lines.append("### 历史轮次（多轮修订时才有）")
        lines.append("")
        for index in range(0, len(history), 2):
            lines.append(f"- 第 {index // 2 + 1} 轮 user：{history[index]['content']}")
            if index + 1 < len(history):
                lines.append(f"- 第 {index // 2 + 1} 轮 assistant：{history[index + 1]['content']}")
        lines.append("")
    lines.append("### 当前 user 消息")
    lines.append("")
    lines.append("```text")
    lines.append(final_question)
    lines.append("```")
    lines.append("")
    lines.append("### 请求参数（除 API Key 外与线上完全一致）")
    lines.append("")
    lines.append("```json")
    lines.append(
        json.dumps(
            {
                "model": "deepseek-chat（库里可改）",
                "temperature": 0.0,
                "max_tokens": 2048,
                "response_format": {"type": "json_object"},
                "messages": f"[system({len(system_content)} 字), ...历史, user({len(final_question)} 字)]",
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    lines.append("```")
    return "\n".join(lines)


def _dump_templates() -> str:
    """导出提示词模板（库里当前生效版本）。"""
    parts = ["# 提示词模板（数据库 t_prompt_template 当前生效版本）", ""]
    for code in ("GENERATE", "REPAIR"):
        try:
            content = prompt_builder.load_template(code)
        except RuntimeError as exc:
            content = f"（读取失败：{exc}）"
        parts.append(f"## {code}（{len(content)} 字）")
        parts.append("")
        parts.append("```text")
        parts.append(content)
        parts.append("```")
        parts.append("")
    return "\n".join(parts)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="导出一次问答发给大模型的完整内容（不调模型）")
    parser.add_argument("--question", default="", help="用户问题")
    parser.add_argument("--ds-id", type=int, default=None, help="知识库 id（不传用默认库）")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出 Markdown 路径")
    parser.add_argument("--append", action="store_true", help="追加到已有文件（不覆盖）")
    parser.add_argument("--template", action="store_true", help="只导出提示词模板")
    args = parser.parse_args()

    if args.template:
        text = _dump_templates()
    elif args.question.strip():
        text = _section(args.question.strip(), args.ds_id)
    else:
        parser.error("要么传 --question，要么传 --template")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if args.append else "w"
    with out.open(mode, encoding="utf-8") as handle:
        if mode == "w":
            handle.write("# AI 输入样本（真实请求体，自动生成）\n")
            handle.write("\n> 由 `uv run python -m app.tools.prompt_dump` 生成；只组装 prompt，不调用模型。\n")
        handle.write(text)
        handle.write("\n")
    size = out.stat().st_size
    print(f"已写入 {out}（{size} 字节）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
