"""O2 干扰表治理 + 错配枚举修复（M33-P1，仅本地平台库 sqlgen / ds_id=2）。

背景（docs/25 O2）：
- ac_resource / ac_role / ac_role_resource 是权限系统表，混进核心池；
- ac_user 是系统操作员/收费员表，中文名却叫「用户表」，且带密码/血型/身高等隐私列；
- enum_mapping 旧逻辑按裸列名驼峰兜底，会把 ac_user.status_ / m_c_market_userinfo.status
  误绑成用电客户的 statusCode。

本脚本只做三件数据清洗（不碰案例/问答/评测数据）：
1. ac_resource / ac_role / ac_role_resource → pool_status=2（关注但不注入 Prompt）；
2. ac_user.business_name → 「系统操作员/收费员表」（不含「用户/客户/用电」）；16 个隐私/认证列 is_deprecated=1；
3. 清空 ac_user / m_c_market_userinfo 上被误标为 statusCode 的 code_type / code_type_source。

用法（在 server/ 目录，默认 dry-run，不写库）：
    uv run python -m app.tools.clean_epmp_noise              # 预览
    uv run python -m app.tools.clean_epmp_noise --dry-run    # 预览（显式）
    uv run python -m app.tools.clean_epmp_noise --apply      # 备份 → 事务写库 → 刷新 schema_context

产物：
    seed/epmp/clean-noise-v1.sql             幂等清洗 SQL（只改 ds_id=2）
    import/epmp/M33-O2-干扰表审计.md          审计清单（受影响行、ac_* 表盘点、未触碰数据计数）
    backup/epmp-noise-backup-<ts>.sql         仅 --apply 生成的回滚 SQL

注意：enum_mapping.py 的黑名单收紧由 M33-P1 另一处改动负责；本脚本不修改 Python 服务代码。
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import text

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):  # pragma: no cover
    pass

from app.core.db import PlatformSession
from app.services.schema_context import schema_context

ROOT = Path(__file__).resolve().parents[3]
SEED_DIR = ROOT / "seed" / "epmp"
IMPORT_DIR = ROOT / "import" / "epmp"
BACKUP_DIR = ROOT / "backup"
SQL_OUT = SEED_DIR / "clean-noise-v1.sql"
AUDIT_OUT = IMPORT_DIR / "M33-O2-干扰表审计.md"

DS_ID = 2
PROMOTE_TABLES = ("ac_resource", "ac_role", "ac_role_resource")
AC_USER_NAME = "系统操作员/收费员表"
AC_USER_DEPRECATE = (
    "password",
    "blood_type",
    "height",
    "weight",
    "feature",
    "birthday",
    "photo",
    "qq",
    "wx",
    "pwd_changed",
    "need_auth_code",
    "account_non_locked",
    "change_time",
    "recommended_role",
    "recommended",
    "code",
)
STATUS_CODE_TABLES = ("ac_user", "m_c_market_userinfo")
# 只做审计记录、不做任何修改的案例/问答表
UNTOUCHED_TABLES = ("t_sql_example", "t_chat_session", "t_chat_message", "t_llm_call_log")


def _sql_str(value) -> str:
    if value is None:
        return "NULL"
    return "'" + str(value).replace("\\", "\\\\").replace("'", "''") + "'"


def _read_state(db) -> dict:
    tables = {
        row["table_name"]: dict(row)
        for row in db.execute(
            text(
                "SELECT table_name, pool_status, business_name, column_count "
                "FROM t_table_dict WHERE ds_id = :ds"
            ),
            {"ds": DS_ID},
        ).mappings()
    }
    ac_tables = {
        row["table_name"]: dict(row)
        for row in db.execute(
            text(
                "SELECT table_name, pool_status, business_name, column_count "
                "FROM t_table_dict WHERE ds_id = :ds AND (table_name LIKE 'ac\\_%' OR table_name = 'm_c_market_userinfo') "
                "ORDER BY table_name"
            ),
            {"ds": DS_ID},
        ).mappings()
    }
    ac_user_cols = {
        row["column_name"]: dict(row)
        for row in db.execute(
            text(
                "SELECT column_name, business_name, is_deprecated, review_status, is_enum, "
                "code_type, code_type_source FROM t_column_dict "
                "WHERE ds_id = :ds AND table_name = 'ac_user' ORDER BY id"
            ),
            {"ds": DS_ID},
        ).mappings()
    }
    status_rows = [
        dict(row)
        for row in db.execute(
            text(
                "SELECT table_name, column_name, code_type, code_type_source, is_enum, review_status "
                "FROM t_column_dict WHERE ds_id = :ds AND table_name IN ('ac_user', 'm_c_market_userinfo') "
                "AND code_type = 'statusCode' ORDER BY table_name, column_name"
            ),
            {"ds": DS_ID},
        ).mappings()
    ]
    # 其它 pool_status=2 的干扰表（关注但不注入）
    pool2_tables = [
        dict(row)
        for row in db.execute(
            text(
                "SELECT table_name, pool_status, business_name FROM t_table_dict "
                "WHERE ds_id = :ds AND pool_status = 2 ORDER BY table_name"
            ),
            {"ds": DS_ID},
        ).mappings()
    ]
    untouched = {}
    for table in UNTOUCHED_TABLES:
        try:
            untouched[table] = db.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar_one()
        except Exception:  # noqa: BLE001 - 表不存在时跳过
            continue
    try:
        untouched["t_sql_example (ds_id=2)"] = db.execute(
            text("SELECT COUNT(*) FROM t_sql_example WHERE ds_id = :ds"), {"ds": DS_ID}
        ).scalar_one()
    except Exception:  # noqa: BLE001
        pass
    return {
        "tables": tables,
        "ac_tables": ac_tables,
        "ac_user_cols": ac_user_cols,
        "status_rows": status_rows,
        "pool2_tables": pool2_tables,
        "untouched": untouched,
    }


def _plan(state: dict) -> dict:
    """根据当前状态算出「实际会变」的行（幂等：已经是目标值的不计入 affected）。"""
    promote_changes = []
    for table in PROMOTE_TABLES:
        row = state["tables"].get(table)
        if row is None:
            continue
        if int(row["pool_status"] or 0) != 2:
            promote_changes.append({"table": table, "old_pool": row["pool_status"], "new_pool": 2})
    ac_user = state["tables"].get("ac_user")
    rename_change = None
    if ac_user is not None and (ac_user.get("business_name") or "") != AC_USER_NAME:
        rename_change = {
            "table": "ac_user",
            "old_name": ac_user.get("business_name"),
            "new_name": AC_USER_NAME,
        }
    deprecate_changes = []
    missing_deprecate = []
    for column in AC_USER_DEPRECATE:
        row = state["ac_user_cols"].get(column)
        if row is None:
            missing_deprecate.append(column)
            continue
        if int(row.get("is_deprecated") or 0) != 1:
            deprecate_changes.append(
                {"table": "ac_user", "column": column, "old": row.get("is_deprecated"), "new": 1}
            )
    status_changes = []
    for row in state["status_rows"]:
        if (row.get("code_type") or "") == "statusCode":
            status_changes.append(
                {
                    "table": row["table_name"],
                    "column": row["column_name"],
                    "old_code_type": row["code_type"],
                    "old_source": row["code_type_source"],
                }
            )
    other_pool2 = [row for row in state["pool2_tables"] if row["table_name"] not in PROMOTE_TABLES]
    return {
        "promote": promote_changes,
        "rename": rename_change,
        "deprecate": deprecate_changes,
        "missing_deprecate": missing_deprecate,
        "status_clear": status_changes,
        "pool2_other": other_pool2,
    }


def build_sql() -> str:
    out = [
        "-- =============================================================",
        "-- O2 干扰表治理 + 错配枚举修复（ds_id=2，幂等）",
        "-- 由 server/app/tools/clean_epmp_noise.py 生成；仅作用于本地平台库 sqlgen",
        f"-- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "-- 安全：只 UPDATE ds_id=2；不触碰 t_sql_example / t_chat_* / 现有评测集；可重复执行",
        "-- =============================================================",
        "SET NAMES utf8mb4;",
        "START TRANSACTION;",
        "",
        "-- 1) 权限系统表移出核心池 → 关注但不注入 prompt",
        "UPDATE `t_table_dict` SET `pool_status` = 2",
        " WHERE `ds_id` = 2 AND `table_name` IN ('ac_resource', 'ac_role', 'ac_role_resource');",
        "",
        "-- 2) ac_user 是系统操作员/收费员表，与客户业务无关",
        f"UPDATE `t_table_dict` SET `business_name` = {_sql_str(AC_USER_NAME)}",
        " WHERE `ds_id` = 2 AND `table_name` = 'ac_user';",
        "",
        "-- 3) ac_user 隐私/认证列标记弃用（不再参与 prompt 注入与字段白名单）",
        "UPDATE `t_column_dict` SET `is_deprecated` = 1",
        " WHERE `ds_id` = 2 AND `table_name` = 'ac_user' AND `column_name` IN ("
        + ", ".join(_sql_str(item) for item in AC_USER_DEPRECATE)
        + ");",
        "",
        "-- 4) 清空 ac_user / m_c_market_userinfo 被误标为 statusCode 的枚举映射",
        "UPDATE `t_column_dict` SET `code_type` = NULL, `code_type_source` = NULL",
        " WHERE `ds_id` = 2 AND `table_name` IN ('ac_user', 'm_c_market_userinfo')",
        "   AND `code_type` = 'statusCode';",
        "",
        "COMMIT;",
        "",
        "-- 验证（执行后）：",
        "--   SELECT table_name,pool_status,business_name FROM t_table_dict WHERE ds_id=2 AND table_name IN ('ac_resource','ac_role','ac_role_resource','ac_user');",
        "--   SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND table_name='ac_user' AND is_deprecated=1;   -- 期望 16",
        "--   SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND table_name IN ('ac_user','m_c_market_userinfo') AND code_type='statusCode'; -- 期望 0",
        "--   SELECT COUNT(*) FROM t_table_dict WHERE ds_id=2 AND pool_status=1;  -- 仍为 60（ac_user 保留在核心池）",
    ]
    return "\n".join(out) + "\n"


def _backup_sql(state: dict, plan: dict, stamp: str) -> str:
    out = [
        "-- =============================================================",
        "-- O2 回滚 SQL（apply 前备份）",
        f"-- 生成时间：{stamp}；仅用于恢复本次 clean_epmp_noise.py 修改的行",
        "-- 用法：mysql -uroot -proot123 sqlgen < 本文件",
        "-- =============================================================",
        "START TRANSACTION;",
    ]
    for item in plan["promote"]:
        row = state["tables"][item["table"]]
        out.append(
            f"UPDATE `t_table_dict` SET `pool_status` = {int(row['pool_status'] or 0)} "
            f"WHERE `ds_id` = {DS_ID} AND `table_name` = {_sql_str(item['table'])};"
        )
    if plan["rename"]:
        row = state["tables"]["ac_user"]
        out.append(
            f"UPDATE `t_table_dict` SET `business_name` = {_sql_str(row.get('business_name'))} "
            f"WHERE `ds_id` = {DS_ID} AND `table_name` = 'ac_user';"
        )
    for item in plan["deprecate"]:
        row = state["ac_user_cols"][item["column"]]
        out.append(
            f"UPDATE `t_column_dict` SET `is_deprecated` = {int(row.get('is_deprecated') or 0)} "
            f"WHERE `ds_id` = {DS_ID} AND `table_name` = 'ac_user' AND `column_name` = {_sql_str(item['column'])};"
        )
    for item in plan["status_clear"]:
        row = next(
            r for r in state["status_rows"]
            if r["table_name"] == item["table"] and r["column_name"] == item["column"]
        )
        out.append(
            f"UPDATE `t_column_dict` SET `code_type` = {_sql_str(row.get('code_type'))}, "
            f"`code_type_source` = {_sql_str(row.get('code_type_source'))} "
            f"WHERE `ds_id` = {DS_ID} AND `table_name` = {_sql_str(item['table'])} "
            f"AND `column_name` = {_sql_str(item['column'])};"
        )
    out.append("COMMIT;")
    return "\n".join(out) + "\n"


def _apply(state: dict, plan: dict) -> None:
    with PlatformSession() as db:
        try:
            if plan["promote"]:
                db.execute(
                    text(
                        "UPDATE t_table_dict SET pool_status = 2 WHERE ds_id = :ds "
                        "AND table_name IN ('ac_resource','ac_role','ac_role_resource')"
                    ),
                    {"ds": DS_ID},
                )
            if plan["rename"]:
                db.execute(
                    text(
                        "UPDATE t_table_dict SET business_name = :name WHERE ds_id = :ds AND table_name = 'ac_user'"
                    ),
                    {"name": AC_USER_NAME, "ds": DS_ID},
                )
            if plan["deprecate"]:
                db.execute(
                    text(
                        "UPDATE t_column_dict SET is_deprecated = 1 WHERE ds_id = :ds "
                        "AND table_name = 'ac_user' AND column_name IN ("
                        + ", ".join(f":c{i}" for i in range(len(plan["deprecate"])))
                        + ")"
                    ),
                    {"ds": DS_ID, **{f"c{i}": item["column"] for i, item in enumerate(plan["deprecate"])}},
                )
            if plan["status_clear"]:
                db.execute(
                    text(
                        "UPDATE t_column_dict SET code_type = NULL, code_type_source = NULL "
                        "WHERE ds_id = :ds AND table_name IN ('ac_user','m_c_market_userinfo') "
                        "AND code_type = 'statusCode'"
                    ),
                    {"ds": DS_ID},
                )
            db.commit()
        except Exception:
            db.rollback()
            raise


def _md_table(headers: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in row) + " |")
    return "\n".join(lines)


def build_audit(state: dict, plan: dict, after_state: dict | None, mode: str, stamp: str, backup_path: str | None) -> str:
    applied = after_state is not None
    out = [
        "# M33-P1 · O2 干扰表治理 / 错配枚举修复审计清单",
        "",
        f"- 生成时间：{stamp}",
        f"- 模式：**{'--apply（已写库）' if applied else '--dry-run（仅预览，未写库）'}**",
        f"- 作用范围：`sqlgen` 平台库，`ds_id={DS_ID}`；未触碰生产库与案例/问答/评测数据",
        f"- 幂等 SQL：`seed/epmp/clean-noise-v1.sql`",
        f"- 回滚备份：{('`' + backup_path + '`') if backup_path else '（apply 时生成 `backup/epmp-noise-backup-<ts>.sql`）'}",
        "",
        "## 1. 受影响行（本次实际变化）",
        "",
    ]
    rows = []
    for item in plan["promote"]:
        rows.append(["t_table_dict", f"{item['table']}.pool_status", item["old_pool"], item["new_pool"], "权限系统表移出核心池"])
    if plan["rename"]:
        rows.append(["t_table_dict", "ac_user.business_name", plan["rename"]["old_name"], plan["rename"]["new_name"], "避免 2-gram 反向召回"])
    for item in plan["deprecate"]:
        rows.append(["t_column_dict", f"ac_user.{item['column']}.is_deprecated", item["old"], item["new"], "隐私/认证列，退出 prompt"])
    for item in plan["status_clear"]:
        rows.append(["t_column_dict", f"{item['table']}.{item['column']}.code_type", item["old_code_type"], "NULL", "误绑 statusCode，清空"])
    if rows:
        out.append(_md_table(["表", "行/列", "旧值", "新值", "原因"], rows))
    else:
        out.append("（当前数据已全部是目标状态，无需变更）")
    out.append("")
    out.append("汇总：")
    out.append(f"- 表池调整：**{len(plan['promote'])}** 行（目标 pool_status=2）")
    out.append(f"- ac_user 表中文名：**{1 if plan['rename'] else 0}** 行")
    out.append(f"- ac_user 隐私/认证列弃用：**{len(plan['deprecate'])}** 行（清单共 {len(AC_USER_DEPRECATE)} 列）")
    out.append(f"- statusCode 误标清理：**{len(plan['status_clear'])}** 行")
    if plan["missing_deprecate"]:
        out.append(f"- ⚠️ ac_user 中不存在的待弃用列：{plan['missing_deprecate']}")
    out.append("")
    if after_state is not None:
        out.append("### 写库后校验")
        out.append("")
        after_pool1 = sum(1 for row in after_state["tables"].values() if int(row["pool_status"] or 0) == 1)
        after_dep = sum(
            1 for row in after_state["ac_user_cols"].values() if int(row.get("is_deprecated") or 0) == 1
        )
        after_status = len(after_state["status_rows"])
        out.append(
            _md_table(
                ["指标", "执行前", "执行后", "期望"],
                [
                    ["核心池表数（pool_status=1）", sum(1 for r in state["tables"].values() if int(r["pool_status"] or 0) == 1), after_pool1, "60（ac_user 保留）"],
                    ["ac_user.business_name", state["tables"]["ac_user"].get("business_name"), after_state["tables"]["ac_user"].get("business_name"), AC_USER_NAME],
                    ["ac_user 弃用列数", sum(1 for r in state["ac_user_cols"].values() if int(r.get("is_deprecated") or 0) == 1), after_dep, "16"],
                    ["ac_user/m_c_market_userinfo 的 statusCode 数", len(state["status_rows"]), after_status, "0"],
                    ["ac_* / market_userinfo 中 pool_status=2 的表数", sum(1 for r in state["pool2_tables"] if r["table_name"] in PROMOTE_TABLES or r["table_name"] not in PROMOTE_TABLES), sum(1 for r in after_state["ac_tables"].values() if int(r["pool_status"] or 0) == 2), "3（本脚本提升）+ 原有"],
                ],
            )
        )
        out.append("")
    out.append("## 2. 其它 pool_status=2 的干扰表（关注但不注入）")
    out.append("")
    if plan["pool2_other"]:
        out.append(_md_table(
            ["表名", "pool_status", "中文名", "说明"],
            [[r["table_name"], r["pool_status"], r.get("business_name") or "", "原本已是 pool_status=2，未改动"] for r in plan["pool2_other"]],
        ))
    else:
        out.append("执行前没有其它 pool_status=2 的表；本次将 `ac_resource`、`ac_role`、`ac_role_resource` 三张权限系统表提升为 pool_status=2 后，它们是仅有的 pool_status=2 表。")
    out.append("")
    out.append("### ac_* / market_userinfo 表盘点（执行前）")
    out.append("")
    out.append(_md_table(
        ["表名", "pool_status", "中文名", "处置"],
        [
            [
                r["table_name"],
                r["pool_status"],
                (r.get("business_name") or "")[:40],
                (
                    "已提升为 pool_status=2（本次）" if r["table_name"] in PROMOTE_TABLES and any(p["table"] == r["table_name"] for p in plan["promote"])
                    else ("目标 pool_status=2（已是）" if r["table_name"] in PROMOTE_TABLES else ("核心池；仅改中文名+弃用隐私列" if r["table_name"] == "ac_user" else "未改动"))
                ),
            ]
            for r in state["ac_tables"].values()
        ],
    ))
    out.append("")
    out.append("> 说明：`ac_user` 保留 `pool_status=1`（收费员案例仍要查 `ac_user.user_name`），但中文名改为「系统操作员/收费员表」（避免 2-gram「用电客户」反向召回）并弃用 16 个隐私/认证列；`m_c_market_userinfo` 本身已是 pool_status=0，只清理误标 code_type。")
    out.append("> 弃用列严格按 docs/25 O2 列表（16 列）；`sex/mobile/email/idcard/tel/address` 等联系/身份字段未在本轮弃用，保留给收费员/联系人场景使用，如需更严格可在下一轮追加。")
    out.append("")
    out.append("## 3. 未触碰的数据（防误伤核对）")
    out.append("")
    untouched_rows = []
    for table, count in state["untouched"].items():
        after_count = after_state["untouched"].get(table) if after_state else count
        untouched_rows.append([table, count, after_count, "未改动（仅计数）"])
    out.append(_md_table(["表", "执行前行数", "执行后行数", "说明"], untouched_rows))
    out.append("")
    out.append("- 本脚本不写 `t_sql_example` / `t_chat_session` / `t_chat_message` / 评测集文件；2026-11-26 之前的案例/问答数据保持不变。")
    out.append("")
    out.append("## 4. enum_mapping 配合改动（另行提交，不在本脚本内）")
    out.append("")
    out.append("- `enum_mapping.resolve_column_codes` 第 2 步将收紧裸列名兜底：`status/status_/type/type_/category/flag/state/code/level/kind/mode` 不再做驼峰推断；显式 `t_column_dict.code_type` 与 `t_column_enum` 保持优先。")
    out.append("- 该改动与本次数据清洗相互独立；即使有历史 `statusCode` 残留，也会被本次 SQL 清掉。")
    out.append("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="O2 干扰表治理 + 错配枚举修复（ds_id=2）")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="只预览并生成 SQL/审计清单（默认）")
    group.add_argument("--apply", action="store_true", help="备份后写库并刷新 schema_context")
    parser.add_argument("--sql-out", default=str(SQL_OUT))
    parser.add_argument("--audit-out", default=str(AUDIT_OUT))
    args = parser.parse_args(argv)
    apply = bool(args.apply)

    with PlatformSession() as db:
        state = _read_state(db)
    plan = _plan(state)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    print("=" * 78)
    print("O2 干扰表治理 + 错配枚举修复" + ("（--apply 将写库）" if apply else "（dry-run，不写库）"))
    print("=" * 78)
    print(f"表池调整：{len(plan['promote'])} 行 -> {[(p['table'], p['old_pool'], p['new_pool']) for p in plan['promote']]}")
    print(f"ac_user 中文名：{plan['rename']['old_name'] if plan['rename'] else '(已是目标值)'} -> {AC_USER_NAME if plan['rename'] else '不变'}")
    print(f"ac_user 隐私/认证列弃用：{len(plan['deprecate'])} 行（共 {len(AC_USER_DEPRECATE)} 列）")
    if plan["missing_deprecate"]:
        print(f"  ⚠️ 不存在的列：{plan['missing_deprecate']}")
    print(f"statusCode 误标清理：{len(plan['status_clear'])} 行（当前 ac_user/m_c_market_userinfo 的 statusCode 行数={len(state['status_rows'])}）")
    print(f"其它 pool_status=2 表：{[r['table_name'] for r in plan['pool2_other']] or '无'}")
    print(f"未触碰表计数：{state['untouched']}")

    sql = build_sql()
    Path(args.sql_out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.sql_out).write_text(sql, encoding="utf-8")
    print(f"已生成幂等 SQL：{args.sql_out}")

    after_state = None
    backup_path = None
    if apply:
        # 先备份再写库
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        backup_path = str((BACKUP_DIR / f"epmp-noise-backup-{stamp}.sql").relative_to(ROOT)).replace("\\", "/")
        backup_file = BACKUP_DIR / f"epmp-noise-backup-{stamp}.sql"
        backup_file.write_text(_backup_sql(state, plan, stamp), encoding="utf-8")
        print(f"已备份回滚 SQL：{backup_file}")
        _apply(state, plan)
        schema_context.refresh(DS_ID)
        with PlatformSession() as db:
            after_state = _read_state(db)
        print("写库完成，schema_context.refresh(2) 已执行")
        print(f"写库后：核心池={sum(1 for r in after_state['tables'].values() if int(r['pool_status'] or 0)==1)}，"
              f"ac_user 弃用列={sum(1 for r in after_state['ac_user_cols'].values() if int(r.get('is_deprecated') or 0)==1)}，"
              f"statusCode 残留={len(after_state['status_rows'])}")
    audit = build_audit(state, plan, after_state, "apply" if apply else "dry-run", stamp, backup_path)
    has_plan = bool(plan["promote"] or plan["rename"] or plan["deprecate"] or plan["status_clear"])
    if not apply and not has_plan and Path(args.audit_out).exists():
        print(f"无待清洗项；保留已有审计清单：{args.audit_out}")
    else:
        Path(args.audit_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.audit_out).write_text(audit, encoding="utf-8")
        print(f"已生成审计清单：{args.audit_out}")
    if not apply:
        print("当前是 dry-run，未写库。等 Lead 通知 baseline 跑完后再执行 --apply。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
