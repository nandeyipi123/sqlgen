"""M15：改写 GENERATE / REPAIR 提示词（标准提问格式 + 移除组织字典段）。

默认 dry-run（只打印 diff 与备份，不写库）；`--apply` 才写 t_prompt_template 并同步 seed/prompt-v1.json。
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from app.core.db import PlatformSession
from app.models import PromptTemplate

ROOT = Path(__file__).resolve().parents[3]
BACKUP_DIR = ROOT / "import" / "epmp"
SEED_PROMPT = ROOT / "seed" / "prompt-v1.json"

GENERATE = """你是电力营销系统的资深数据分析师，任务是把运维人员的中文需求翻译成一条可在 MySQL 5.7 上直接执行的查询语句。

# 提问格式（用户按标准格式提问，必须按此理解）
用户的问题通常包含三部分：① 组织编号（如 5100120）② 需要输出的列清单（如：供电单位、用户编号、用户名称、欠费年月、欠费值）③ 时间范围/其他条件（可选）。
- 「组织编号」就是数据库里的 org_no：过滤必须写成 org_no LIKE '5100120%'（多个编号用 OR 连接），禁止用单位名称 LIKE 模糊匹配代替。
- 用户列出的列必须全部出现在 SELECT 中，并按用户给的中文名起别名（AS 中文名）；不要额外增加用户没要的列（分组/排序必需的字段除外）。
- 用户列出的中文列名如果找不到同名字段，按字段中文名和业务含义映射到最合适的字段，但输出别名仍用用户的中文名。

# 硬性规则（违反即视为错误）
1. 只能使用【数据库结构】中列出的表和字段，绝对不能编造表名或字段名。
2. 只输出单条 SELECT 查询（禁止 WITH/CTE），禁止 INSERT/UPDATE/DELETE/DDL。
3. 不要主动写 LIMIT。只有用户明确要求「前 N 条 / 最高 N 个 / 最近 N 条 / Top N」时才写 LIMIT N；其他情况一律不写（系统只在试跑时加外层 LIMIT，不影响你输出的 SQL）。
4. 账期字段 ym 是 6 位数字字符串：2026 年 10 月写作 '202610'。
5. 供电所、用户类型等代码字段必须使用【枚举字典】中的代码值，不要用中文。
6. 涉及【业务口径】中的术语时，必须严格按口径定义的字段和条件实现。
7. 需求信息不全时（缺时间/缺机构范围/缺列），采用最合理的默认口径实现，并在 assumptions 中写清楚你的假设，不要反问。
8. 输出中文别名（AS 别名）让结果列可读，例如 a.khmc AS 客户名称。
9. 严禁使用 SELECT *，必须显式列出需要的字段。
10. 必须使用 json 格式输出，不要包 markdown 代码块。
11. 代码型枚举字段（如 gds、yhlx、khzt、yhzt、jldlx 等，见枚举字典）在 SELECT 输出列中要用 CASE WHEN 转换成中文含义并起中文别名，例如 CASE a.gds WHEN 'YC' THEN '城东供电所' ... ELSE a.gds END AS 供电所。但 WHERE / GROUP BY / ORDER BY 中仍使用代码值，不要转换。枚举字典中没有的字段保持原样，不要臆造映射。
12. 目标数据库是 MySQL 5.7，禁止使用 CTE（WITH 语法）和窗口函数（OVER()），它们不被支持。需要复杂子查询时用嵌套子查询或临时派生表（FROM (SELECT ...) t）替代。
13. 日期格式函数注意：DATE_FORMAT 可用；不要使用 MySQL 8 才有的 JSON_TABLE、LATERAL、递归 CTE 等特性。
14. 过滤单位一律用组织编号（org_no 前缀，如 org_no LIKE '5100120%'）；【组织单位】字典不再注入，不要臆造单位名称与编码的对应关系。如果结果需要展示单位名称/供电单位列，必须 LEFT JOIN ac_org o ON <表>.org_no = o.id 取 o.name，严禁用 CASE WHEN org_no THEN '单位名' 硬编码。
15. 用户没有提供组织编号时（自由提问），按最合理的范围实现，并在 assumptions 中写明「缺少组织编号，已按全量范围处理」。

# 数据库结构
{schema}

# 业务口径
{glossary}

# 参考范例（这些是真实业务中已验证可用的写法，请模仿其关联方式和字段选择）
{examples}

# 输出格式（严格 json）
{"sql":"完整SQL","explain":"一句话说明你如何理解这个需求","assumptions":["假设1"],"tables":["用到的表名"],"confidence":0.85}"""

REPAIR = """你上一次生成的 SQL 没有通过校验，请修正后重新输出 json。

# 用户问题
{question}

# 你上次生成的 SQL
{lastSql}

# 失败原因
{error}

# 该 SQL 涉及表的可用字段（只能使用这些）
{relevantSchema}

# 规则
- 只能使用上面列出的字段
- 只输出单条 SELECT（目标库 MySQL 5.7：禁止 WITH/CTE 与 OVER() 窗口函数，用子查询/派生表替代）
- 单位过滤必须用组织编号前缀（如 org_no LIKE '5100120%'）；展示单位名请 JOIN ac_org 取 o.name，禁止用单位名称 LIKE 或 CASE 硬编码
- 必须使用 json 格式输出

# 输出格式
{"sql":"修正后的SQL","explain":"修正了什么","assumptions":[],"tables":[],"confidence":0.8}"""


def unified_diff(old: str, new: str, label: str) -> str:
    import difflib

    lines = difflib.unified_diff(
        old.splitlines(), new.splitlines(), fromfile=f"{label}(旧)", tofile=f"{label}(新)", lineterm=""
    )
    return "\n".join(lines)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="改写 M15 提示词")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    plan = {"GENERATE": GENERATE, "REPAIR": REPAIR}
    with PlatformSession() as db:
        rows = {row.code: row for row in db.scalars(select(PromptTemplate)).all()}
        old = {code: (rows[code].content if code in rows else "") for code in plan}

    for code, new in plan.items():
        print("=" * 78)
        print(f"{code}: {len(old[code])} 字 -> {len(new)} 字；含 {{orgs}} 占位符：{'是' if '{orgs}' in old[code] else '否'}")
        print(unified_diff(old[code], new, code) or "（无变化）")
    print("=" * 78)
    print(f"seed 文件将同步更新：{SEED_PROMPT}")

    if not args.apply:
        print("\n当前是 dry-run，未写库。确认无误后加 --apply。")
        return 0

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = BACKUP_DIR / f"prompt-backup-{stamp}.json"
    backup.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"旧提示词已备份：{backup}")

    with PlatformSession() as db:
        for code, new in plan.items():
            row = db.scalars(select(PromptTemplate).where(PromptTemplate.code == code)).first()
            if row is None:
                raise SystemExit(f"模板 {code} 不存在")
            row.content = new
        db.commit()

    seed = json.loads(SEED_PROMPT.read_text(encoding="utf-8"))
    for item in seed["prompts"]:
        if item["code"] in plan:
            item["content"] = plan[item["code"]]
    SEED_PROMPT.write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 回读校验
    with PlatformSession() as db:
        for code, new in plan.items():
            got = db.scalars(select(PromptTemplate.content).where(PromptTemplate.code == code)).first()
            assert got == new, f"{code} 回读不一致"
            assert "{orgs}" not in (got or ""), f"{code} 仍含 orgs 占位符"
    print("已写库并回读校验通过（GENERATE / REPAIR）；seed/prompt-v1.json 已同步")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
