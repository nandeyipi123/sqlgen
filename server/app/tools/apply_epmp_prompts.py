"""O8：把 `seed/epmp/prompt-epmp-v2.sql` 幂等 upsert 到 `t_prompt_template`。

默认 **dry-run**（只打印将写入的 code / 长度 / diff 摘要，不写库）；`--apply` 才真正写库。
SQL 文件是唯一事实来源（由 sqlglot 解析 INSERT ... ON DUPLICATE KEY UPDATE 里的
`code/content/remark`），脚本只做：
- 仅允许 `GENERATE_DS_<n>` / `REPAIR_DS_<n>` 形式的库级模板 code（防误改全局 5 段模板）；
- 已存在则更新 content/remark，不存在则新增；不删除/不触碰其它模板；
- 写库后回读校验；可重复执行（幂等）。

用法（在 server/ 目录）：

    uv run python -m app.tools.apply_epmp_prompts              # dry-run（打印 diff 摘要）
    uv run python -m app.tools.apply_epmp_prompts --apply      # 写入 t_prompt_template
    uv run python -m app.tools.apply_epmp_prompts --file ../seed/epmp/prompt-epmp-v2.sql --apply
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from pathlib import Path

import sqlglot
from sqlalchemy import select
from sqlglot import exp

from app.core.db import PlatformSession
from app.models import PromptTemplate

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SQL = PROJECT_ROOT / "seed" / "epmp" / "prompt-epmp-v2.sql"

# 库级模板 code 命名约定（O8：load_template 按 {code}_DS_{ds_id} 回退）
DS_CODE_RE = re.compile(r"^(GENERATE|REPAIR)_DS_\d+$")

# 各模板必须保留的占位符（缺了会导致 prompt 组装缺上下文）
REQUIRED_PLACEHOLDERS: dict[str, tuple[str, ...]] = {
    "GENERATE": ("{schema}", "{glossary}", "{examples}"),
    "REPAIR": ("{question}", "{lastSql}", "{error}", "{relevantSchema}"),
}
# 可选占位符（O10 修复上下文；GENERATE_DS_2 不需要）
OPTIONAL_PLACEHOLDERS: dict[str, tuple[str, ...]] = {
    "REPAIR": ("{glossary}", "{exampleHint}"),
}


def parse_prompt_sql(sql_text: str) -> list[dict]:
    """解析模板 SQL 里的 INSERT ... ON DUPLICATE KEY UPDATE，返回 [{code, content, remark}]。

    只读取 `code/content/remark` 三列；其它语句（SET/COMMIT/注释）忽略。
    """
    try:
        statements = sqlglot.parse(sql_text, dialect="mysql")
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"模板 SQL 解析失败：{exc}") from exc
    records: list[dict] = []
    for statement in statements or []:
        if not isinstance(statement, exp.Insert):
            continue
        schema = statement.this
        values = statement.expression
        if not isinstance(schema, exp.Schema) or not isinstance(values, exp.Values):
            continue
        columns = [
            str(identifier.name).lower()
            for identifier in schema.expressions
            if isinstance(identifier, exp.Identifier)
        ]
        if "code" not in columns or "content" not in columns:
            continue
        for row in values.expressions:
            cells = getattr(row, "expressions", [])
            record: dict[str, str] = {}
            for index, column in enumerate(columns):
                if index >= len(cells):
                    continue
                cell = cells[index]
                value = str(cell.this) if isinstance(cell, exp.Literal) else ""
                record[column] = value
            code = (record.get("code") or "").strip()
            content = record.get("content") or ""
            if not code or not content.strip():
                continue
            records.append(
                {
                    "code": code,
                    "content": content,
                    "remark": (record.get("remark") or "").strip(),
                }
            )
    return records


def validate_templates(templates: list[dict]) -> list[str]:
    """校验 code 命名/占位符；返回问题列表（空 = 通过）。"""
    problems: list[str] = []
    if not templates:
        problems.append("SQL 文件里没有解析到任何 GENERATE_DS_*/REPAIR_DS_* 模板")
        return problems
    seen: set[str] = set()
    for template in templates:
        code = template["code"]
        content = template["content"]
        if not DS_CODE_RE.match(code):
            problems.append(f"{code}：只允许 GENERATE_DS_<n> / REPAIR_DS_<n> 形式的库级模板 code")
            continue
        if code in seen:
            problems.append(f"{code}：重复定义")
        seen.add(code)
        base = code.split("_DS_", 1)[0]
        for placeholder in REQUIRED_PLACEHOLDERS.get(base, ()):
            if placeholder not in content:
                problems.append(f"{code}：缺少必需占位符 {placeholder}")
    return problems


def _load_existing(codes: list[str]) -> dict[str, dict]:
    """读库里已存在的模板（code → {content, remark}）。"""
    existing: dict[str, dict] = {}
    with PlatformSession() as db:
        rows = db.scalars(select(PromptTemplate).where(PromptTemplate.code.in_(codes))).all()
        for row in rows:
            existing[row.code] = {"content": row.content or "", "remark": row.remark or ""}
    return existing


def _diff_summary(old: str, new: str, max_lines: int = 14) -> list[str]:
    """生成新旧模板的简短 unified diff（截断到 max_lines 行）。"""
    old_lines = (old or "").splitlines()
    new_lines = (new or "").splitlines()
    diff = list(
        difflib.unified_diff(
            old_lines, new_lines, fromfile="库内现有", tofile="SQL 文件新模板", lineterm="", n=1
        )
    )
    if not diff:
        return []
    if len(diff) > max_lines:
        return diff[:max_lines] + [f"...（diff 共 {len(diff)} 行，已截断）"]
    return diff


def _fmt_change(old: str | None, new: str) -> str:
    if old is None:
        return f"新增（库中不存在）→ 新长度 {len(new)} 字符"
    if old == new:
        return f"无变化（{len(new)} 字符）"
    return f"修改：旧 {len(old)} → 新 {len(new)} 字符（{len(new) - len(old):+d}）"


def apply_templates(templates: list[dict]) -> dict:
    """幂等 upsert（只增/改 DS 模板，不删除任何模板）。"""
    created = updated = unchanged = 0
    with PlatformSession() as db:
        for template in templates:
            code = template["code"]
            row = db.scalars(select(PromptTemplate).where(PromptTemplate.code == code)).first()
            if row is None:
                db.add(
                    PromptTemplate(
                        code=code,
                        content=template["content"],
                        remark=template["remark"] or None,
                    )
                )
                created += 1
                continue
            changed = False
            if (row.content or "") != template["content"]:
                row.content = template["content"]
                changed = True
            remark = template["remark"] or None
            if (row.remark or None) != remark:
                row.remark = remark
                changed = True
            if changed:
                updated += 1
            else:
                unchanged += 1
        db.commit()
    return {"created": created, "updated": updated, "unchanged": unchanged}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="把 EPMP 库级提示词模板 SQL 幂等写入 t_prompt_template（O8）")
    parser.add_argument("--file", default=str(DEFAULT_SQL), help="模板 SQL 文件（默认 seed/epmp/prompt-epmp-v2.sql）")
    parser.add_argument("--apply", action="store_true", help="真正写库（默认 dry-run 只打印 diff 摘要）")
    parser.add_argument("--diff-lines", type=int, default=14, help="dry-run diff 最多打印行数（默认 14）")
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    args = build_parser().parse_args(argv)
    sql_path = Path(args.file)
    if not sql_path.exists():
        print(f"找不到模板 SQL 文件：{sql_path}")
        return 1
    try:
        templates = parse_prompt_sql(sql_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        print(str(exc))
        return 1
    problems = validate_templates(templates)
    if problems:
        print("模板校验未通过（未写库）：")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    existing = _load_existing([template["code"] for template in templates])
    print(f"模板文件：{sql_path}")
    print(f"解析到 {len(templates)} 条 DS 模板：{', '.join(t['code'] for t in templates)}")
    for template in templates:
        code = template["code"]
        old = existing.get(code, {}).get("content")
        print(f"\n[{code}] {_fmt_change(old, template['content'])}")
        if old is not None and old != template["content"]:
            for line in _diff_summary(old, template["content"], args.diff_lines):
                print(f"  {line}")
        elif old is None:
            first_lines = template["content"].splitlines()[:3]
            for line in first_lines:
                print(f"  + {line}")
            print(f"  ...（共 {len(template['content'].splitlines())} 行 / {len(template['content'])} 字符）")

    if not args.apply:
        print("\n[dry-run] 未写库；确认无误后加 --apply 写入 t_prompt_template（不影响全局 5 段模板）。")
        return 0

    result = apply_templates(templates)
    print(
        f"\n已写入 t_prompt_template：新增 {result['created']} 条，更新 {result['updated']} 条，"
        f"无变化 {result['unchanged']} 条（全局模板未动）"
    )
    # 回读校验
    with PlatformSession() as db:
        rows = db.scalars(
            select(PromptTemplate).where(
                PromptTemplate.code.in_([t["code"] for t in templates])
            )
        ).all()
        for row in rows:
            print(f"  回读 {row.code}：{len(row.content or '')} 字符，remark={row.remark!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
