"""数仓表导入（M18）：把 `wj_pro_epmp`（Doris）的常用表，按生产的 DDL 注释落到本地结构库 + 知识库字典。

背景与决策（2026-11-19 与用户确认）：
- 数仓 `wj_pro_epmp`（Doris，10.11.0.207:9030）有 epmp 最常用的 279 张表，但**没有 DDL 注释**；
- 本地 `import/epmp/raw/epmp_tables.json` / `epmp_columns.json` 是**生产 epmp 的元数据导出**，带表/字段注释（字段注释覆盖 92%）；
- 因此本工具：数仓取「表清单」→ 生产元数据取「DDL 注释」→ 建本地 `epmp_mock` 表 + 写平台字典（`t_table_dict` / `t_column_dict`）；
- 表池策略：**当前范例引用的表才纳入池（pool_status=1）**，其余导入为 `pool_status=0`（未纳入），
  以后新增范例需要时再入池；
- `xls_*` 33 张是数仓自建的临时导出表（带日期、几十~几百字段），生产 epmp 没有对应 DDL → **默认跳过**；
- 视图默认跳过（用户明确范例不用视图）。

用法（凭据只从环境变量读，不落库）：
    # 预览（不写任何东西）
    set WH_HOST=... ; set WH_PORT=9030 ; set WH_USER=... ; set WH_PASS=...
    uv run python -m app.tools.migrate_warehouse

    # 写库（生成 DDL/清单 → 建本地表 → 写平台字典 → 刷新缓存 → 出报告）
    uv run python -m app.tools.migrate_warehouse --apply

    # 可选：连 xls_* 临时表也导入（用数仓类型、无注释）
    uv run python -m app.tools.migrate_warehouse --include-xls --apply

    # 本地结构库连接（默认 root/root123@127.0.0.1:3306）
    set LOCAL_DB_HOST=127.0.0.1 ; set LOCAL_DB_PASSWORD=...

产物：
- import/epmp/warehouse/wj-tables.json   数仓表/字段原样清单
- import/epmp/warehouse/ddl-wj.sql       生成的 CREATE TABLE 语句（可审阅/重放）
- import/epmp/M6-数仓表导入.md           本次导入报告（含回滚方式）
"""

import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import pymysql
from sqlalchemy import select

from app.core.db import PlatformSession
from app.models import ColumnDict, SqlExample, TableDict
from app.services.schema_context import schema_context

ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = ROOT / "import" / "epmp" / "raw"
OUT_DIR = ROOT / "import" / "epmp" / "warehouse"
REPORT_PATH = ROOT / "import" / "epmp" / "M6-数仓表导入.md"

WAREHOUSE_SCHEMA = "wj_pro_epmp"
LOCAL_SCHEMA = "epmp_mock"
DEFAULT_DS_ID = 2

# 拼接 business_name 时在这些字符处截断（取注释的第一句）
_NAME_CUTS = (":", "：", ")", "）", "（", "(", "\n", "；", ";")
MAX_BUSINESS_NAME = 40


def _env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None or value == "":
        raise SystemExit(f"缺少环境变量 {name}")
    return value


def _connect_warehouse() -> pymysql.connections.Connection:
    return pymysql.connect(
        host=_env("WH_HOST"),
        port=int(_env("WH_PORT", "9030")),
        user=_env("WH_USER"),
        password=_env("WH_PASS"),
        charset="utf8mb4",
        connect_timeout=10,
        read_timeout=120,
    )


def _connect_local() -> pymysql.connections.Connection:
    return pymysql.connect(
        host=_env("LOCAL_DB_HOST", "127.0.0.1"),
        port=int(_env("LOCAL_DB_PORT", "3306")),
        user=_env("LOCAL_DB_USER", "root"),
        password=_env("LOCAL_DB_PASSWORD", "root123"),
        charset="utf8mb4",
        connect_timeout=10,
    )


# ---------- 数据获取 ----------
def fetch_warehouse() -> tuple[list[dict], list[dict]]:
    """从数仓拉表清单与字段（只读）。"""
    conn = _connect_warehouse()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT TABLE_NAME, TABLE_TYPE, TABLE_COMMENT FROM information_schema.tables "
                "WHERE TABLE_SCHEMA=%s ORDER BY TABLE_NAME",
                (WAREHOUSE_SCHEMA,),
            )
            tables = [
                {"tableName": name, "tableType": ttype, "tableComment": comment or ""}
                for name, ttype, comment in cur.fetchall()
            ]
            cur.execute(
                "SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY "
                "FROM information_schema.columns WHERE TABLE_SCHEMA=%s "
                "ORDER BY TABLE_NAME, ORDINAL_POSITION",
                (WAREHOUSE_SCHEMA,),
            )
            columns = [
                {
                    "tableName": name,
                    "columnName": col,
                    "columnType": ctype,
                    "isNullable": nullable,
                    "columnKey": key,
                }
                for name, col, ctype, nullable, key in cur.fetchall()
            ]
    finally:
        conn.close()
    return tables, columns


def load_prod_meta() -> tuple[dict[str, dict], dict[str, dict[str, dict]]]:
    """读取生产 epmp 元数据导出（带注释）。"""
    tables = {
        row["table_name"]: row
        for row in json.loads((RAW_DIR / "epmp_tables.json").read_text(encoding="utf-8"))
    }
    columns: dict[str, dict[str, dict]] = {}
    for row in json.loads((RAW_DIR / "epmp_columns.json").read_text(encoding="utf-8")):
        columns.setdefault(row["table_name"], {})[row["column_name"]] = row
    return tables, columns


def example_tables(ds_id: int) -> set[str]:
    """当前知识库启用范例引用的表（用于决定哪些表纳入池）。"""
    import sqlglot
    from sqlglot import exp

    with PlatformSession() as db:
        rows = db.scalars(
            select(SqlExample).where(SqlExample.ds_id == ds_id, SqlExample.enabled == 1)
        ).all()
    found: set[str] = set()
    for row in rows:
        try:
            tree = sqlglot.parse_one(row.sql_text or "", dialect="mysql")
            for table in tree.find_all(exp.Table):
                if table.name:
                    found.add(table.name.lower())
        except Exception:  # noqa: BLE001 - 解析失败不影响导入
            continue
    return found


# ---------- DDL 生成 ----------
def business_name_of(comment: str | None) -> str | None:
    """注释 → 中文短名：取第一句（在冒号/括号/换行处截断），最长 40 字。"""
    text = (comment or "").strip()
    if not text:
        return None
    for cut in _NAME_CUTS:
        index = text.find(cut)
        if index > 0:
            text = text[:index]
    text = text.strip()
    if not text:
        return None
    return text[:MAX_BUSINESS_NAME]


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "''")


def _clip(text: str | None, limit: int = 480) -> str | None:
    """平台字典的注释列是 VARCHAR(512)：生产注释可能超长，入库前截断（完整注释保留在 ddl-wj.sql）。"""
    value = (text or "").strip()
    if not value:
        return None
    return value[:limit]


def build_table_ddl(table_name: str, columns: dict[str, dict]) -> str:
    """按生产元数据生成 CREATE TABLE IF NOT EXISTS（只保结构 + 注释，不带默认值/自增）。"""
    ordered = sorted(columns.values(), key=lambda item: item.get("ordinal_position") or 0)
    lines: list[str] = []
    for column in ordered:
        name = column["column_name"]
        ctype = column["column_type"]
        nullable = "NULL" if str(column.get("is_nullable", "YES")).upper() == "YES" else "NOT NULL"
        comment = (column.get("column_comment") or "").strip()
        piece = f"  `{name}` {ctype} {nullable}"
        if comment:
            piece += f" COMMENT '{_escape(comment)}'"
        lines.append(piece)
    primary = [
        column["column_name"]
        for column in ordered
        if str(column.get("column_key") or "").upper() == "PRI"
        and str(column.get("is_nullable", "YES")).upper() == "NO"
    ]
    if primary:
        lines.append("  PRIMARY KEY (" + ", ".join(f"`{name}`" for name in primary) + ")")
    body = ",\n".join(lines)
    return f"CREATE TABLE IF NOT EXISTS `{table_name}` (\n{body}\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;"


def build_plan(
    wh_tables: list[dict],
    prod_tables: dict[str, dict],
    include_xls: bool,
) -> dict:
    """对比数仓/生产/本地，形成导入计划。"""
    base = [row for row in wh_tables if row["tableType"] == "BASE TABLE"]
    views = [row for row in wh_tables if row["tableType"] != "BASE TABLE"]
    xls = [row for row in base if row["tableName"].startswith("xls_")]
    candidates = [row for row in base if row["tableName"].startswith("xls_") is False]
    skip_no_ddl = [] if include_xls else [row["tableName"] for row in xls]
    usable = candidates + (xls if include_xls else [])
    with_local = {row["tableName"] for row in usable if row["tableName"] in prod_tables}
    without_local = [row["tableName"] for row in usable if row["tableName"] not in prod_tables]
    return {
        "base": base,
        "views": views,
        "xls": xls,
        "usable": usable,
        "skip_no_ddl": skip_no_ddl,
        "with_local_ddl": sorted(with_local),
        "without_local_ddl": sorted(without_local),
    }


# ---------- 应用 ----------
def apply_local_ddl(statements: list[tuple[str, str]]) -> dict:
    """在本地结构库建表（幂等）。statements: [(table_name, sql)]。"""
    conn = _connect_local()
    created, existed = 0, 0
    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{LOCAL_SCHEMA}` DEFAULT CHARSET utf8mb4")
            cur.execute(f"USE `{LOCAL_SCHEMA}`")
            cur.execute("SHOW TABLES")
            existing = {row[0] for row in cur.fetchall()}
            for table_name, sql in statements:
                if table_name in existing:
                    existed += 1
                    continue
                cur.execute(sql)
                created += 1
        conn.commit()
    finally:
        conn.close()
    return {"created": created, "existed": existed}


def upsert_dict(
    ds_id: int,
    table_columns: dict[str, dict[str, dict]],
    table_comments: dict[str, str],
    pool_rule_tables: set[str],
) -> dict:
    """写平台字典：新表 pool_status=0（除非被范例引用）、新字段按注释填中文名并审核。"""
    now = datetime.now()
    created_tables = updated_tables = created_columns = updated_columns = 0
    pooled: list[str] = []
    with PlatformSession() as db:
        existing_tables = {
            row.table_name: row
            for row in db.scalars(select(TableDict).where(TableDict.ds_id == ds_id)).all()
        }
        for table_name, columns in table_columns.items():
            comment = _clip(table_comments.get(table_name))
            row = existing_tables.get(table_name)
            if row is None:
                in_examples = table_name.lower() in pool_rule_tables
                row = TableDict(
                    ds_id=ds_id,
                    table_name=table_name,
                    table_comment=comment,
                    business_name=business_name_of(comment),
                    column_count=len(columns),
                    pool_status=1 if in_examples else 0,
                    is_common=0,
                    source="WAREHOUSE",
                    sync_at=now,
                )
                db.add(row)
                existing_tables[table_name] = row
                created_tables += 1
                if in_examples:
                    pooled.append(table_name)
            else:
                # 只补空/更新库侧信息，人工填的中文名、池状态、常用标记一律不动
                if comment and not row.table_comment:
                    row.table_comment = comment
                if not row.business_name and comment:
                    row.business_name = business_name_of(comment)
                row.column_count = len(columns)
                row.sync_at = now
                updated_tables += 1

        existing_columns = {
            (row.table_name, row.column_name): row
            for row in db.scalars(select(ColumnDict).where(ColumnDict.ds_id == ds_id)).all()
        }
        for table_name, columns in table_columns.items():
            for column_name, column in columns.items():
                key = (table_name, column_name)
                comment = _clip(column.get("column_comment"))
                row = existing_columns.get(key)
                if row is None:
                    business = business_name_of(comment)
                    db.add(
                        ColumnDict(
                            ds_id=ds_id,
                            table_name=table_name,
                            column_name=column_name,
                            data_type=column.get("column_type"),
                            column_comment=comment,
                            business_name=business,
                            review_status=1 if business else 0,
                            is_enum=0,
                            is_deprecated=0,
                            source="WAREHOUSE",
                            sync_at=now,
                        )
                    )
                    created_columns += 1
                else:
                    if column.get("column_type"):
                        row.data_type = column["column_type"]
                    if comment and not row.column_comment:
                        row.column_comment = comment
                    if not row.business_name and comment:
                        row.business_name = business_name_of(comment)
                        if row.review_status == 0:
                            row.review_status = 1
                    row.sync_at = now
                    updated_columns += 1
        db.commit()
    return {
        "createdTables": created_tables,
        "updatedTables": updated_tables,
        "createdColumns": created_columns,
        "updatedColumns": updated_columns,
        "pooledTables": pooled,
    }


def write_report(
    ds_id: int,
    plan: dict,
    stats: dict,
    with_comment: int,
    total_comment: int,
) -> None:
    lines = [
        "# M6 数仓表导入报告（wj_pro_epmp → 本地结构库 + 知识库字典）",
        "",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}；知识库 ds_id={ds_id}；结构库 `{LOCAL_SCHEMA}`",
        "> 数仓：Doris `wj_pro_epmp`（表清单来源）；DDL 注释来源：生产 epmp 元数据导出 `import/epmp/raw/`",
        "",
        "## 1. 汇总",
        "",
        "| 项 | 数量 |",
        "|---|---|",
        f"| 数仓 BASE TABLE | {len(plan['base'])} |",
        f"| 数仓 VIEW（跳过） | {len(plan['views'])} |",
        f"| `xls_*` 临时表（跳过，生产无对应 DDL） | {len(plan['xls'])} |",
        f"| 可导入（生产有 DDL） | {len(plan['with_local_ddl'])} |",
        f"| 生产元数据缺表（未导入） | {len(plan['without_local_ddl'])} |",
        f"| 生产字段注释覆盖 | {with_comment}/{total_comment}（{with_comment / max(total_comment, 1):.1%}） |",
        f"| 本地新建表 | {stats['ddl']['created']} |",
        f"| 本地已存在表（跳过建表） | {stats['ddl']['existed']} |",
        f"| 字典新增表 | {stats['dict']['createdTables']} |",
        f"| 字典更新表 | {stats['dict']['updatedTables']} |",
        f"| 字典新增字段 | {stats['dict']['createdColumns']} |",
        f"| 字典更新字段 | {stats['dict']['updatedColumns']} |",
        "",
        "## 2. 表池策略",
        "",
        "- **只有在当前启用范例里被引用的表 → `pool_status=1`（纳入核心池）**；",
        "- 其余导入表 → `pool_status=0`（未纳入），在「表池管理」里可见，等你以后加范例需要时再勾入池；",
        "- 已有表的池状态/中文名/常用标记**一律不动**。",
        "",
        f"本次因范例引用而自动入池的表：{stats['dict']['pooledTables'] or '无'}",
        "",
        "## 3. 跳过的表",
        "",
        "### 3.1 `xls_*` 数仓临时表（生产 epmp 无 DDL，默认不导入）",
        "",
        "```text",
        "\n".join(plan["skip_no_ddl"]),
        "```",
        "",
        "### 3.2 生产元数据缺表",
        "",
        "```text",
        "\n".join(plan["without_local_ddl"]) or "（无）",
        "```",
        "",
        "## 4. 产物与回滚",
        "",
        "- `import/epmp/warehouse/wj-tables.json`：数仓表/字段原样清单（含类型）",
        "- `import/epmp/warehouse/ddl-wj.sql`：本次生成的全部 CREATE TABLE（可审阅、可重放）",
        "- 回滚方式：",
        "  1. 删除字典：`DELETE FROM t_column_dict WHERE ds_id=? AND source='WAREHOUSE';`"
        " `DELETE FROM t_table_dict WHERE ds_id=? AND source='WAREHOUSE';`",
        "  2. 删除本地表：按 `ddl-wj.sql` 里的表名 `DROP TABLE`（只删本次新增的，不影响原有 84 张）",
        "  3. `POST /api/admin/dict/refresh` 刷新缓存",
        "",
        "## 5. 重复执行",
        "",
        "本工具幂等：本地表 `CREATE TABLE IF NOT EXISTS`；字典按 `(ds_id, table_name)` / "
        "`(ds_id, table_name, column_name)` UPSERT，不会覆盖人工中文名和池状态。",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="数仓 wj_pro_epmp 表导入（默认 dry-run）")
    parser.add_argument("--apply", action="store_true", help="真正建表 + 写字典")
    parser.add_argument("--ds-id", type=int, default=DEFAULT_DS_ID)
    parser.add_argument("--include-xls", action="store_true", help="连 xls_* 临时表也导入（无注释）")
    args = parser.parse_args()

    wh_tables, wh_columns = fetch_warehouse()
    prod_tables, prod_columns = load_prod_meta()
    plan = build_plan(wh_tables, prod_tables, args.include_xls)

    target_tables = [
        name for name in plan["with_local_ddl"] if name in prod_columns
    ]
    covered_cols = sum(len(prod_columns[name]) for name in target_tables)
    commented_cols = sum(
        1
        for name in target_tables
        for column in prod_columns[name].values()
        if (column.get("column_comment") or "").strip()
    )
    with PlatformSession() as db:
        local_dict = {
            row.table_name
            for row in db.scalars(select(TableDict).where(TableDict.ds_id == args.ds_id)).all()
        }
    new_tables = [name for name in target_tables if name not in local_dict]

    print("=" * 78)
    print(f"数仓 {WAREHOUSE_SCHEMA}：BASE TABLE {len(plan['base'])} / VIEW {len(plan['views'])}")
    print(f"可导入（生产有 DDL）：{len(target_tables)} 张；字典已有 {len(target_tables) - len(new_tables)} 张；"
          f"**本次新增 {len(new_tables)} 张**")
    print(f"跳过：xls_* {len(plan['skip_no_ddl'])} 张、生产缺 DDL {len(plan['without_local_ddl'])} 张、VIEW {len(plan['views'])} 张")
    print(f"字段注释覆盖：{commented_cols}/{covered_cols} = {commented_cols / max(covered_cols, 1):.1%}")
    print(f"表名前缀分布（{len(target_tables)} 张）：", dict(Counter(name.split('_')[0] for name in target_tables)))
    print("新增表示例：", new_tables[:15])
    if plan["without_local_ddl"]:
        print("生产元数据缺表（不导入）：", plan["without_local_ddl"])
    print("=" * 78)

    if not args.apply:
        print("当前是 dry-run，未写本地库/字典。确认后加 --apply。")
        return 0

    # 1) 产物：数仓清单
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "wj-tables.json").write_text(
        json.dumps(
            {"generatedAt": datetime.now().isoformat(timespec="seconds"),
             "schema": WAREHOUSE_SCHEMA, "tables": wh_tables, "columns": wh_columns},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )

    # 2) DDL：只对目标表生成（生产元数据）
    statements: list[tuple[str, str]] = []
    ddl_parts = [
        "-- 数仓 wj_pro_epmp 常用表的本地结构（DDL 注释取自生产 epmp 元数据导出）",
        f"-- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"CREATE DATABASE IF NOT EXISTS `{LOCAL_SCHEMA}` DEFAULT CHARSET utf8mb4;",
        f"USE `{LOCAL_SCHEMA}`;",
        "",
    ]
    for name in target_tables:
        sql = build_table_ddl(name, prod_columns[name])
        statements.append((name, sql))
        ddl_parts.append(sql)
        ddl_parts.append("")
    (OUT_DIR / "ddl-wj.sql").write_text("\n".join(ddl_parts), encoding="utf-8")

    # 3) 本地建表
    ddl_stats = apply_local_ddl(statements)

    # 4) 平台字典
    table_comments = {
        name: (prod_tables[name].get("table_comment") or "").strip() for name in target_tables
    }
    table_columns = {name: prod_columns[name] for name in target_tables}
    pool_rule = example_tables(args.ds_id)
    dict_stats = upsert_dict(args.ds_id, table_columns, table_comments, pool_rule)

    # 5) 刷新内存上下文
    schema_context.refresh(args.ds_id)

    stats = {"ddl": ddl_stats, "dict": dict_stats}
    write_report(args.ds_id, plan, stats, commented_cols, covered_cols)

    with PlatformSession() as db:
        total_tables = len(db.scalars(select(TableDict).where(TableDict.ds_id == args.ds_id)).all())
    snapshot = schema_context.get_snapshot(args.ds_id)
    core = sum(1 for table in (snapshot.tables if snapshot else []) if table.pool_status == 1)
    print("导入完成：")
    print(f"  本地 {LOCAL_SCHEMA}：新建 {ddl_stats['created']} 张（已存在跳过 {ddl_stats['existed']} 张）")
    print(f"  字典：新增表 {dict_stats['createdTables']} / 更新 {dict_stats['updatedTables']}；"
          f"新增字段 {dict_stats['createdColumns']} / 更新 {dict_stats['updatedColumns']}；"
          f"自动入池 {dict_stats['pooledTables'] or '无'}")
    print(f"  ds_id={args.ds_id} 字典表总数 {total_tables}，核心池 {core}")
    print(f"  产物：{OUT_DIR / 'ddl-wj.sql'}、{OUT_DIR / 'wj-tables.json'}")
    print(f"  报告：{REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
