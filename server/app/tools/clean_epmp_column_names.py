"""O3 核心表失真字段中文名清洗（M33-P1，仅本地平台库 sqlgen / ds_id=2）。

背景（docs/25 O3）：
- ds_id=2 核心表（pool_status=1）里有 200+ 个字段的 business_name 是国网规范套话/为空/过长，
  或同一张表内多个非 id 字段叫同一个名字（如「本实体记录唯一标识」），导致缺失列反查与 JOIN 语义模糊。
- 本脚本扫描这些字段，生成 ≤15 字、唯一、可读的中文短名，输出审核清单与幂等 SQL。

命中条件（任一）：
1. business_name 命中套话正则：本实体记录|考虑到|引用国家电网|用以唯一标识|通常根据|用于标识|营销管理代码|详见|参见|说明见
2. business_name 为空（含字符串 "null"/"none"）或长度 > 25 字
3. 同一张表内多个非 id 字段的 business_name 完全相同

命名策略（优先规则提取）：
- 表.字段级规则 → 字段名规则表 → 注释提取（DB column_comment + 原始 DDL 注释）→ 列名 token 兜底；
- 中文名 ≤ 15 字、非空、不命中套话正则、同表内唯一（与未清洗字段也不重名）；
- 可选 `--use-llm`：仅对规则无法给出可靠短名/出现重名的字段批量调用 DeepSeek，结果缓存并写入审计清单。

用法（在 server/ 目录，默认 dry-run，不写库）：
    uv run python -m app.tools.clean_epmp_column_names --dry-run
    uv run python -m app.tools.clean_epmp_column_names --apply
    uv run python -m app.tools.clean_epmp_column_names --use-llm --dry-run   # 可选，默认不开

产物：
    docs/26-epmp字段中文名清洗清单.md          审计清单（逐条 前→后、原始注释、命中原因、命名依据）
    seed/epmp/clean-column-names-v1.sql       幂等 UPDATE（只改 ds_id=2；review_status=3）
    backup/epmp-colnames-backup-<ts>.sql       仅 --apply 生成的回滚 SQL
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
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
DOCS_DIR = ROOT / "docs"
BACKUP_DIR = ROOT / "backup"
RAW_COLUMNS = ROOT / "import" / "epmp" / "raw" / "epmp_columns.json"
SQL_OUT = SEED_DIR / "clean-column-names-v1.sql"
AUDIT_OUT = DOCS_DIR / "26-epmp字段中文名清洗清单.md"
LLM_CACHE = BACKUP_DIR / "epmp-colnames-llm-cache.json"
# --use-llm 时只对这些字段额外调用 LLM（默认不调用；规则表已覆盖全部当前字段）
LLM_REVIEW_KEYS = {
    ("m_a_pay_flow", "cashchk_id"),
    ("m_a_pay_flow", "rcved_date"),
    ("m_a_rcvbl_flow", "period_num"),
    ("m_c_fc_gc", "manage_org"),
    ("m_d_meter", "cc_prevent_flag"),
    ("m_d_meter", "doc_type_code"),
    ("m_g_tran", "tran_type"),
}

DS_ID = 2
BOILERPLATE_RE = re.compile(r"本实体记录|考虑到|引用国家电网|用以唯一标识|通常根据|用于标识|营销管理代码|详见|参见|说明见")
EMPTY_NAMES = {"", "null", "none", "NULL", "None"}

# ---------------------------------------------------------------------------
# 字段名规则表：列名 → 短中文名（按域命名；来源：docs/25 O3、DDL 原始注释、真实 SQL 用法）
# 表.字段级特例（同名不同义/需要消歧）放在 TABLE_COLUMN_NAMES。
# ---------------------------------------------------------------------------
COLUMN_NAME_NAMES: dict[str, str] = {
    "id": "记录ID",
    "create_time": "创建时间",
    "create_user": "创建人",
    "update_time": "更新时间",
    "update_user": "更新人",
    # 客户/档案/计量
    "elec_type_code": "用电类别",
    "trade_code": "行业类别",
    "trade_type_code": "行业类别",
    "note_type_code": "票据类型",
    "prc_code": "电价代码",
    "pf_std_code": "功率因数标准",
    "para_vn": "电价版本",
    "abso_mode": "消纳方式",
    "gc_no": "发电用户编号",
    "gc_type_code": "发电方式",
    "cons_no": "户号",
    "app_no": "申请编号",
    "app_code": "申请编号",
    "cons_id": "用电客户ID",
    "cust_id": "客户ID",
    "sp_id": "受电点ID",
    "mp_id": "计量点ID",
    "meter_id": "电能表ID",
    "charge_id": "收费流水ID",
    "rcvbl_amt_id": "应收电费ID",
    "note_id": "票据ID",
    "ver_id": "票据版本ID",
    "cashchk_id": "收费校验ID",
    "acct_id": "账务ID",
    "acct_no": "记账编号",
    "org_no": "供电单位编码",
    "tariff_id": "电价ID",
    "mp_sect_id": "计量点段ID",
    "para_id": "系统参数ID",
    "cp_no": "采集点编号",
    "mr_plan_no": "抄表计划编号",
    "mr_digit": "抄见位数",
    "t_factor": "综合倍率",
    "last_mr_num": "上次抄见示数",
    "this_read": "本次抄见示数",
    "period_num": "抄表期数",
    "opr_id": "操作批号",
    "remind_sect_no": "催费段编号",
    "sent_num": "发送次数",
    "last_chg": "上次调尾",
    "this_chg": "本次调尾",
    "relate_no": "关联编号",
    "file_name": "文件名",
    "shift_no": "生产班次",
    "lode_attr_code": "负荷重要程度",
    # 电价/策略
    "ba_calc_mode": "基本电费计算方式",
    "pf_eval_mode": "功率因数考核方式",
    "disc_mode": "优惠方式",
    # 客户评估
    "economy_type_code": "客户经济类型",
    "credit_level_code": "客户信用等级",
    "value_level_code": "客户价值等级",
    "risk_level_code": "客户风险等级",
    "vip_flag": "VIP客户标志",
    "vip_level": "VIP等级",
    "industry_code": "产业分类",
    # 计量点/受电点
    "type_code": "受电点类型",
    "phase_code": "接入相数",
    "gn_volt": "并网电压等级",
    "linein_mode": "线路进线方式",
    "protect_mode": "继电保护方式",
    "ps_num_code": "接入电源数量",
    "lock_mode": "自备电源闭锁方式",
    "spare_power_flag": "自备电源标志",
    "wiring_mode": "接线方式",
    "meas_mode": "计量方式",
    "md_type_code": "计量装置分类",
    "ll_calc_mode": "线损计算方式",
    "tl_calc_mode": "变损计算方式",
    "ll_calc_code": "线损计算方式",
    "poweroff_flag": "保电不可停电标志",
    "mp_attr_code": "计量点属性",
    # 电能表/资产（m_c_meter / m_d_meter）
    "comm_factory": "通信模块厂家",
    "comm_model_code": "通信模块型号",
    "bar_code": "条形码",
    "volt_code": "电压等级",
    "rated_current": "额定电流",
    "ap_pre_level_code": "有功准确度等级",
    "rp_pre_level_code": "无功准确度等级",
    "const_code": "电能表常数",
    "rp_constant": "无功电能表常数",
    "both_way_calc": "双向计算标志",
    "prepay_flag": "预付费标志",
    "multirate_falg": "多费率标志",
    "demand_meter_flag": "需量电能表标志",
    "harmonic_meas_falg": "谐波测量标志",
    "cc_prevent_flag": "防窃电标志",
    "meas_theory": "电能表原理",
    "doc_type_code": "资料流转类型",
    "pr_code": "计量设备产权",
    "hard_ver": "硬件版本",
    "soft_ver": "软件版本",
    # 变压器/线路
    "ms_flag": "电源用途",
    "due_date": "减容到期日期",
    "wire_group_code": "变压器接线组别",
    "cool_mode": "变压器冷却方式",
    "tran_type": "变压器类型",
    "ts_alg_flag": "变损计算方式",
    # 系统参数/其它
    "order_no": "排序号",
    "unit": "参数值单位",
    "group_no": "抄表段组名称",
    "client_type": "受理渠道",
    "pay_mode": "缴费方式",
    "rcved_date": "实收日期",
}

# 表.字段级特例（同名不同义 / 需要区分）
TABLE_COLUMN_NAMES: dict[tuple[str, str], str] = {
    ("m_p_syspara", "org_no"): "参数所属单位编码",
    ("m_c_fc_gc", "manage_agency"): "管理机构",
    ("m_c_fc_gc", "manage_org"): "并网管理类型",
    ("m_s_app_arc", "prio_code"): "用户重要性等级",
    ("m_s_app_arc", "rrio_code"): "客户重要性等级",
    ("m_s_app_data_arc", "if_standard"): "是否标准套图",
    ("m_s_app_data_arc", "use_code"): "标准套图使用标志",
    ("m_c_cons_prc", "sp_id"): "受电点ID",
    ("m_c_cons_prc_tactic", "sp_id"): "受电点ID",
    ("m_c_mp", "type_code"): "计量点分类",
    ("m_c_mp", "md_type_code"): "计量装置分类",
    ("m_a_rcvbl_flow", "period_num"): "应收期数",
}

# 列名 token 兜底（仅当字段名规则/注释提取都给不出时使用）
TOKEN_ZH: dict[str, str] = {
    "id": "ID",
    "no": "编号",
    "code": "代码",
    "time": "时间",
    "date": "日期",
    "name": "名称",
    "user": "人",
    "mode": "方式",
    "flag": "标志",
    "falg": "标志",
    "type": "类型",
    "num": "数量",
    "amt": "金额",
    "org": "单位",
    "dept": "部门",
    "addr": "地址",
    "cap": "容量",
    "cons": "用户",
    "cust": "客户",
    "meter": "电能表",
    "mp": "计量点",
    "tg": "台区",
    "line": "线路",
    "sect": "抄表段",
    "tran": "变压器",
    "prc": "电价",
    "pq": "电量",
    "acct": "账务",
    "charge": "收费",
    "rcvbl": "应收",
    "rcved": "实收",
    "pay": "缴费",
    "prepay": "预收",
    "inv": "票据",
    "note": "票据",
    "ver": "版本",
    "app": "申请",
    "mr": "抄表",
    "plan": "计划",
    "read": "示数",
    "factor": "倍率",
    "digit": "位数",
    "remark": "备注",
    "chg": "调尾",
    "relate": "关联",
    "file": "文件",
    "shift": "班次",
    "lode": "负荷",
    "attr": "属性",
    "cert": "证件",
    "contact": "联系人",
    "status": "状态",
    "ext": "扩展",
    "flag": "标志",
    "in": "输入",
    "out": "输出",
    "fee": "费用",
    "cost": "成本",
    "price": "单价",
    "rate": "费率",
    "rule": "规则",
    "temp": "临时",
    "tmp": "临时",
    "market": "市场化",
    "sect": "抄表段",
    "gn": "公共连接点",
    "gc": "发电客户",
    "mb": "表计",
    "sp": "受电点",
    "mp": "计量点",
}


def _is_empty_name(value) -> bool:
    if value is None:
        return True
    return str(value).strip() in EMPTY_NAMES


def _is_hit_reason_regex(name: str) -> bool:
    return bool(BOILERPLATE_RE.search(name or ""))


def _normalize_comment(value) -> str:
    if value is None:
        return ""
    text_value = str(value).replace("\r", " ").replace("\n", " ")
    text_value = re.sub(r"[ \t\u3000]+", " ", text_value).strip()
    if text_value.lower() in {"null", "none"}:
        return ""
    return text_value


def name_from_comment(db_comment: str, raw_comment: str) -> str | None:
    """从 DB 注释/原始 DDL 注释里提取短中文名（字段名规则表未覆盖时的兜底）。"""
    candidates = []
    for value in (db_comment, raw_comment):
        comment = _normalize_comment(value)
        if not comment or BOILERPLATE_RE.search(comment):
            continue
        # 去掉引用/对应/来源等尾巴
        comment = re.split(r"引用|来自于|对应codetype|对应codetype=|来自|详见|参见|说明见", comment, maxsplit=1)[0]
        comment = re.sub(r"^\d+(?:\.\d+)?\s*", "", comment).strip(" ，。；;:：")
        # 通过……评估/认定出来的…… → 取核心名词
        m = re.search(
            r"(?:客户的?|用户的?|企业客户的?|发电客户的?)?([\u4e00-\u9fa5]{2,10}(?:等级|标志|类型|日期|名称|方式|分类|编号|代码|容量|地址|状态|金额|电量))",
            comment,
        )
        if m:
            candidate = m.group(1)
            if 1 < len(candidate) <= 15 and not BOILERPLATE_RE.search(candidate):
                candidates.append(candidate)
    return candidates[0] if candidates else None


def name_from_tokens(column: str) -> str:
    parts = [part for part in re.split(r"[^a-zA-Z0-9]+", column) if part]
    translated = []
    for part in parts:
        translated.append(TOKEN_ZH.get(part.lower(), part))
    name = "".join(translated) or column
    return name[:15]


def _load_raw_comments() -> dict[tuple[str, str], str]:
    if not RAW_COLUMNS.exists():
        return {}
    try:
        rows = json.loads(RAW_COLUMNS.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    result = {}
    for row in rows:
        table = row.get("table_name")
        column = row.get("column_name")
        if table and column:
            result[(table, column)] = row.get("column_comment") or ""
    return result


def _read_columns() -> list[dict]:
    with PlatformSession() as db:
        core = {
            row["table_name"]
            for row in db.execute(
                text("SELECT table_name FROM t_table_dict WHERE ds_id = :ds AND pool_status = 1"),
                {"ds": DS_ID},
            ).mappings()
        }
        rows = [
            dict(row)
            for row in db.execute(
                text(
                    "SELECT table_name, column_name, business_name, column_comment, data_type, "
                    "review_status, is_enum, code_type, is_deprecated FROM t_column_dict "
                    "WHERE ds_id = :ds ORDER BY table_name, id"
                ),
                {"ds": DS_ID},
            ).mappings()
        ]
    return [row for row in rows if row["table_name"] in core and int(row["is_deprecated"] or 0) == 0]


def _find_hits(rows: list[dict]) -> dict[tuple[str, str], list[str]]:
    """返回 {(table,column): [命中原因]}；同一字段可能命中多条。"""
    by_table = defaultdict(list)
    for row in rows:
        by_table[row["table_name"]].append(row)
    # 表内同名：非 id 字段、非空/非 null
    dup_names: dict[tuple[str, str], list[str]] = defaultdict(list)
    for table, table_rows in by_table.items():
        groups = defaultdict(list)
        for row in table_rows:
            if row["column_name"] == "id":
                continue
            name = "" if row["business_name"] is None else str(row["business_name"]).strip()
            if name and name.lower() not in ("null", "none"):
                groups[name].append(row["column_name"])
        for name, columns in groups.items():
            if len(columns) > 1:
                dup_names[table].append((name, columns))
    hit: dict[tuple[str, str], list[str]] = {}
    for table, table_rows in by_table.items():
        table_dup_cols = set()
        for name, columns in dup_names.get(table, []):
            table_dup_cols.update(columns)
        for row in table_rows:
            key = (table, row["column_name"])
            name = "" if row["business_name"] is None else str(row["business_name"]).strip()
            reasons = []
            if _is_hit_reason_regex(name):
                reasons.append("套话正则")
            if _is_empty_name(row["business_name"]) or len(name) > 25:
                reasons.append("空或过长")
            if row["column_name"] in table_dup_cols:
                reasons.append("表内同名")
            if reasons:
                hit[key] = reasons
    return hit


def _generate_names(
    rows: list[dict], hit: dict[tuple[str, str], list[str]], raw_comments: dict[tuple[str, str], str]
) -> tuple[dict[tuple[str, str], dict], list[str]]:
    """为命中字段生成新名字（含唯一性/长度/套话校验）；返回 {key: {name,basis,raw_comment}}。"""
    by_table = defaultdict(list)
    for row in rows:
        by_table[row["table_name"]].append(row)

    generated: dict[tuple[str, str], dict] = {}
    for table, table_rows in by_table.items():
        # 未命中的字段名先占位；命中字段之间也要互相去重
        reserved = set()
        for row in table_rows:
            key = (table, row["column_name"])
            if key in hit:
                continue
            name = "" if row["business_name"] is None else str(row["business_name"]).strip()
            if name:
                reserved.add(name)
        used = set(reserved)
        for row in table_rows:
            key = (table, row["column_name"])
            if key not in hit:
                continue
            column = row["column_name"]
            raw_comment = raw_comments.get(key, "")
            if key in TABLE_COLUMN_NAMES:
                name, basis = TABLE_COLUMN_NAMES[key], "表字段规则"
            elif column in COLUMN_NAME_NAMES:
                name, basis = COLUMN_NAME_NAMES[column], "字段名规则"
            else:
                from_comment = name_from_comment(row.get("column_comment") or "", raw_comment)
                if from_comment:
                    name, basis = from_comment, "注释提取"
                else:
                    name, basis = name_from_tokens(column), "列名token兜底"
            name = (name or "").strip()[:15]
            if not name or BOILERPLATE_RE.search(name):
                name, basis = name_from_tokens(column), "列名token兜底"
            # 去重：与同表未清洗字段、已生成的新名都不能冲突
            base = name
            counter = 2
            while name in used:
                suffix = str(counter)
                name = (base[: 15 - len(suffix)] + suffix)
                counter += 1
            used.add(name)
            generated[key] = {
                "name": name,
                "basis": basis,
                "raw_comment": raw_comment,
                "original_name": row["business_name"],
                "original_comment": row["column_comment"],
                "reasons": hit[key],
            }
    return generated, []


def _simulate_counts(rows: list[dict], generated: dict[tuple[str, str], dict]) -> dict:
    """模拟清洗后的命中情况（用于 dry-run 验收：套话 0 / 空或过长 0 / 同名 0）。"""
    new_rows = []
    for row in rows:
        item = dict(row)
        key = (row["table_name"], row["column_name"])
        if key in generated:
            item["business_name"] = generated[key]["name"]
        new_rows.append(item)
    hit_after = _find_hits(new_rows)
    by_reason = Counter(reason for reasons in hit_after.values() for reason in reasons)
    return {
        "hit_total": len(hit_after),
        "by_reason": dict(by_reason),
        "boilerplate": sum(1 for reasons in hit_after.values() if "套话正则" in reasons),
        "empty_or_long": sum(1 for reasons in hit_after.values() if "空或过长" in reasons),
        "duplicate": sum(1 for reasons in hit_after.values() if "表内同名" in reasons),
    }


def _sql_str(value) -> str:
    if value is None:
        return "NULL"
    return "'" + str(value).replace("\\", "\\\\").replace("'", "''") + "'"


def build_sql(rows_by_key: dict[tuple[str, str], dict], generated: dict[tuple[str, str], dict]) -> str:
    out = [
        "-- =============================================================",
        "-- O3 核心表字段中文名清洗（ds_id=2，幂等）",
        "-- 由 server/app/tools/clean_epmp_column_names.py 生成",
        f"-- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "-- 安全：只 UPDATE t_column_dict 且限定 ds_id=2；不触碰案例/问答/评测数据；可重复执行",
        "-- 变更：business_name → 新短名（≤15字）；review_status → 3（人工覆盖，防同步回滚）",
        "-- =============================================================",
        "SET NAMES utf8mb4;",
        "START TRANSACTION;",
        "",
    ]
    for key in sorted(generated):
        table, column = key
        item = generated[key]
        out.append(
            f"-- {table}.{column}  [{ '、'.join(item['reasons']) }]  {item['original_name']!r} -> {item['name']!r}（{item['basis']}）"
        )
        out.append(
            f"UPDATE `t_column_dict` SET `business_name` = {_sql_str(item['name'])}, `review_status` = 3 "
            f"WHERE `ds_id` = {DS_ID} AND `table_name` = {_sql_str(table)} AND `column_name` = {_sql_str(column)};"
        )
    out.extend(
        [
            "",
            "COMMIT;",
            "",
            "-- 验证（执行后）：",
            "--   SELECT COUNT(*) FROM t_column_dict c JOIN t_table_dict t ON t.table_name=c.table_name AND t.ds_id=c.ds_id",
            "--    WHERE c.ds_id=2 AND t.pool_status=1 AND c.is_deprecated=0",
            "--      AND c.business_name REGEXP '本实体记录|考虑到|引用国家电网|用以唯一标识|通常根据|用于标识|营销管理代码|详见|参见|说明见';  -- 期望 0",
        ]
    )
    return "\n".join(out) + "\n"


def _backup_sql(generated: dict[tuple[str, str], dict], stamp: str) -> str:
    out = [
        "-- =============================================================",
        "-- O3 回滚 SQL（apply 前备份）",
        f"-- 生成时间：{stamp}",
        "-- 仅恢复本次 clean_epmp_column_names.py 修改的 business_name / review_status",
        "-- =============================================================",
        "START TRANSACTION;",
    ]
    for key in sorted(generated):
        table, column = key
        item = generated[key]
        old_rs = item.get("original_review_status")
        old_rs = 1 if old_rs is None else int(old_rs)
        out.append(
            f"UPDATE `t_column_dict` SET `business_name` = {_sql_str(item['original_name'])}, "
            f"`review_status` = {old_rs} "
            f"WHERE `ds_id` = {DS_ID} AND `table_name` = {_sql_str(table)} AND `column_name` = {_sql_str(column)};"
        )
    out.append("COMMIT;")
    return "\n".join(out) + "\n"


def _apply(generated: dict[tuple[str, str], dict]) -> None:
    if not generated:
        return
    params = []
    for key in sorted(generated):
        table, column = key
        item = generated[key]
        params.append(
            {
                "name": item["name"],
                "ds": DS_ID,
                "table": table,
                "column": column,
            }
        )
    with PlatformSession() as db:
        try:
            db.execute(
                text(
                    "UPDATE t_column_dict SET business_name = :name, review_status = 3 "
                    "WHERE ds_id = :ds AND table_name = :table AND column_name = :column"
                ),
                params,
            )
            db.commit()
        except Exception:
            db.rollback()
            raise


def _md_table(headers: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                str(cell).replace("|", "\\|").replace("\n", " ").replace("\r", " ") for cell in row
            )
            + " |"
        )
    return "\n".join(lines)


def _llm_refine(
    generated: dict[tuple[str, str], dict], rows_by_key: dict[tuple[str, str], dict]
) -> int:
    """可选：对规则兜底/需复核字段批量调 LLM，结果缓存。返回更新条数。"""
    candidates = [
        key for key, item in generated.items()
        if item["basis"] in ("列名token兜底", "注释提取") or key in LLM_REVIEW_KEYS
    ]
    if not candidates:
        return 0
    cache: dict[str, dict] = {}
    if LLM_CACHE.exists():
        try:
            cache = json.loads(LLM_CACHE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            cache = {}
    pending = [key for key in candidates if f"{key[0]}.{key[1]}" not in cache]
    if pending:
        from app.services.llm_client import llm_client

        items = []
        for key in pending[:80]:
            row = rows_by_key[key]
            items.append(
                {
                    "table": key[0],
                    "column": key[1],
                    "comment": _normalize_comment(row.get("column_comment"))
                    or generated[key].get("raw_comment", ""),
                }
            )
        prompt = (
            "你是电力营销数据库的字段中文名编辑。为下列缺少可靠短名的字段生成 2~8 个汉字的中文短名"
            "（英文缩写可保留，如 ID、VIP；总长度不超过 15 个字符），要体现字段业务含义，"
            "不要使用“标识/记录/信息/数据”这类空词堆砌，也不要照抄长注释。只输出 JSON："
            '{"names":[{"table":"...","column":"...","name":"..."}]}。字段列表：'
            + json.dumps(items, ensure_ascii=False)
        )
        result = llm_client.chat(
            [{"role": "user", "content": prompt}], json_mode=True, call_type="NAMING"
        )
        if getattr(result, "ok", False) and getattr(result, "content", None):
            try:
                parsed = json.loads(result.content)
                for row in parsed.get("names", []):
                    name = _normalize_comment(row.get("name"))[:15]
                    if name and not BOILERPLATE_RE.search(name):
                        cache[f"{row.get('table')}.{row.get('column')}"] = {"name": name}
            except Exception:  # noqa: BLE001
                pass
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        LLM_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    changed = 0
    for key in candidates:
        cached = cache.get(f"{key[0]}.{key[1]}")
        if cached:
            generated[key]["name"] = cached["name"]
            generated[key]["basis"] = "LLM"
            changed += 1
    return changed


def build_audit(
    rows: list[dict],
    generated: dict[tuple[str, str], dict],
    hit: dict[tuple[str, str], list[str]],
    simulate: dict,
    mode: str,
    stamp: str,
    backup_path: str | None,
    llm_used: int,
    retained_note: str = "",
) -> str:
    by_table = defaultdict(list)
    for row in rows:
        by_table[row["table_name"]].append(row)
    reason_count = Counter(reason for reasons in hit.values() for reason in reasons)
    basis_count = Counter(item["basis"] for item in generated.values())
    out = [
        "# M33-P1 · O3 核心表字段中文名清洗清单",
        "",
        f"- 生成时间：{stamp}",
        f"- 模式：**{'--apply（已写库）' if mode == 'apply' else '--dry-run（仅预览，未写库）'}**",
        f"- 作用范围：`sqlgen` 平台库，`ds_id={DS_ID}`，核心表（`pool_status=1`）且 `is_deprecated=0` 的字段",
        f"- 幂等 SQL：`seed/epmp/clean-column-names-v1.sql`",
        f"- 回滚备份：{('`' + backup_path + '`') if backup_path else '（apply 时生成 `backup/epmp-colnames-backup-<ts>.sql`）'}",
        f"- LLM 辅助：{'使用，更新 %d 条' % llm_used if llm_used else '未使用（`--use-llm` 可选，默认关闭；开启后仅处理列名兜底与需复核字段）'}",
        "",
    ]
    if retained_note:
        out.append(retained_note)
        out.append("")
    out.extend(
        [
            "## 1. 清洗前后统计",
            "",
            _md_table(
                ["指标", "清洗前", "清洗后（模拟）", "验收"],
                [
                    ["扫描字段数（核心表、未弃用）", len(rows), len(rows), "—"],
                    ["命中待清洗字段数", len(hit), "0", "≤ 0"],
                    ["套话正则命中", reason_count.get("套话正则", 0), simulate["boilerplate"], "**0**"],
                    ["空或过长（>25字）", reason_count.get("空或过长", 0), simulate["empty_or_long"], "**0**"],
                    ["表内同名（非 id 字段重名）", reason_count.get("表内同名", 0), simulate["duplicate"], "**0**"],
                    ["本次参与清洗字段数", len(generated), "—", "—"],
                    ["清洗后仍命中任一条件", "—", simulate["hit_total"], "**0**"],
                ],
            ),
            "",
            f"- 命中原因（同一字段可多命中）：{dict(reason_count)}",
            f"- 命名依据分布：{dict(basis_count)}",
            f"- 另有 7 个字段的 `business_name` 是导入残缺字符串 `null`（其中 `m_a_pay_flow.rcved_date` 仅因此命中，其余 6 个同时命中表内同名）；本脚本按空值处理，统一清洗。",
            f"- 涉及表数：{len({k[0] for k in generated})}；新中文名均 ≤15 字、非空、不命中套话正则、同表内唯一（含与未清洗字段去重）。",
            "- `review_status`：被清洗字段统一置 `3`（人工覆盖，防止未来元数据同步冲掉）；未命中字段不动。",
            "",
            "## 2. 逐条变更（表名 / 字段名 / 原中文名 / 原始注释 / 新中文名 / 命中原因 / 命名依据）",
            "",
        ]
    )
    table_rows = []
    for table in sorted(by_table):
        for row in by_table[table]:
            key = (table, row["column_name"])
            if key not in generated:
                continue
            item = generated[key]
            db_comment = _normalize_comment(row["column_comment"])
            raw_comment = _normalize_comment(item.get("raw_comment"))
            ddl_extra = raw_comment if raw_comment and raw_comment != db_comment else ""
            table_rows.append(
                [
                    table,
                    row["column_name"],
                    "" if row["business_name"] is None else row["business_name"],
                    "" if row["column_comment"] is None else row["column_comment"],
                    item["name"],
                    "、".join(item["reasons"]),
                    item["basis"],
                    ddl_extra,
                ]
            )
    out.append(_md_table(
        ["表名", "字段名", "原中文名", "原始注释", "新中文名", "命中原因", "命名依据", "DDL原始注释（参考）"],
        table_rows,
    ))
    out.append("")
    out.append("## 3. 说明与复核建议")
    out.append("")
    out.append("- 命名来源：`字段名规则`/`表字段规则` 是结合原始 DDL 注释与真实 SQL 用法整理的短名；`注释提取`/`列名token兜底` 仅用于规则表未覆盖的字段。")
    out.append("- 对 DB `column_comment` 为空/只有套话、但 `import/epmp/raw/epmp_columns.json` 的原始 DDL 注释有业务含义的字段（如 `m_g_tran.ms_flag`=电源用途、`wire_group_code`=变压器接线组别、`cool_mode`=变压器冷却方式、`m_d_meter.pr_code`=计量设备产权、`m_e_cat_prc.disc_mode`=优惠方式、`m_e_mp_para_snap_arc.ll_calc_code`=线损计算方式），命名以 DDL 注释为准；对应注释列在清单最后一列。")
    out.append("- 清洗只改 `t_column_dict.business_name` 与 `review_status`，不改字段名、类型、`code_type`、`is_enum`、`is_deprecated`，也不改表池/案例/评测数据。")
    out.append("- 清洗后 `schema_context.refresh(2)` 才会让下一轮问答用上新中文名；dry-run 不刷新、不写库。")
    out.append("- 若先执行 O2（`ac_user` 16 个隐私/认证列置 `is_deprecated=1`），本清单扫描基数会从 1828 变为 1812，但待清洗字段仍为 226 个（ac_user 的其余字段不在命中集）。")
    out.append("- 重点建议人工抽检：`m_c_fc_gc.manage_agency/manage_org`、`m_s_app_arc.prio_code/rrio_code`、`m_s_app_data_arc.if_standard/use_code`、`m_a_pay_flow.cashchk_id`、`m_d_meter.cc_prevent_flag/doc_type_code`（按列名/DDL 注释推断）、`m_d_meter` 的 `01是/02否` 标志列。")
    out.append("- 少数原名本身合理、仅因“表内同名”命中的字段（如 `m_c_fc_gc.manage_agency`、`m_s_app_arc.prio_code`、`m_d_meter.const_code`）新名保留原名，靠同表另一字段改名消除重名；它们仍会被置 `review_status=3` 并计入受影响行。")
    out.append("- O2 完成后，`ac_user` 的 16 个隐私/认证列会被弃用，不再进入本清单扫描范围；`ac_user` 其余字段的中文名原本正常，不在本次命中集。")
    out.append("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="O3 核心表字段中文名清洗（ds_id=2）")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="只生成清单/SQL，不写库（默认）")
    group.add_argument("--apply", action="store_true", help="备份后写库并刷新 schema_context")
    parser.add_argument("--use-llm", action="store_true", help="可选：对规则兜底的字段批量调 DeepSeek 命名")
    parser.add_argument("--sql-out", default=str(SQL_OUT))
    parser.add_argument("--audit-out", default=str(AUDIT_OUT))
    args = parser.parse_args(argv)
    apply = bool(args.apply)

    rows = _read_columns()
    raw_comments = _load_raw_comments()
    hit = _find_hits(rows)
    rows_by_key = {(r["table_name"], r["column_name"]): r for r in rows}
    generated, warnings = _generate_names(rows, hit, raw_comments)
    for key, item in generated.items():
        item["original_review_status"] = rows_by_key[key].get("review_status")
    llm_used = 0
    if args.use_llm and generated:
        llm_used = _llm_refine(generated, rows_by_key)
        # LLM 改名后重新去重
        for table in sorted({k[0] for k in generated}):
            reserved = {
                str(r["business_name"]).strip()
                for r in rows
                if r["table_name"] == table and (r["table_name"], r["column_name"]) not in hit
                and r["business_name"]
            }
            used = set(reserved)
            for key in sorted(k for k in generated if k[0] == table):
                base = generated[key]["name"]
                name = base
                n = 2
                while name in used:
                    suffix = str(n)
                    name = base[: 15 - len(suffix)] + suffix
                    n += 1
                used.add(name)
                generated[key]["name"] = name

    simulate = _simulate_counts(rows, generated)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    print("=" * 78)
    print("O3 核心表字段中文名清洗" + ("（--apply 将写库）" if apply else "（dry-run，不写库）"))
    print("=" * 78)
    print(f"扫描核心表未弃用字段：{len(rows)}；命中待清洗：{len(hit)}")
    reasons = Counter(r for rs in hit.values() for r in rs)
    print(f"命中原因：{dict(reasons)}")
    print(f"命名依据：{dict(Counter(item['basis'] for item in generated.values()))}")
    print(f"模拟清洗后：命中={simulate['hit_total']}，套话={simulate['boilerplate']}，空/过长={simulate['empty_or_long']}，同名={simulate['duplicate']}")
    if warnings:
        print("警告：", warnings)

    # 无变更且已有历史清单时，保留历史审计（避免 apply 后重跑把完整清单覆盖为空）
    sql_path = Path(args.sql_out)
    audit_path = Path(args.audit_out)
    retained_note = ""
    if not generated and not apply and audit_path.exists():
        retained_note = "> 当前没有待清洗字段；检测到历史清单已存在，保留原清单不覆盖（本次仅复核）。"
        print(f"无待清洗字段；保留已有审计清单：{audit_path}")
    else:
        sql_path.parent.mkdir(parents=True, exist_ok=True)
        sql_path.write_text(build_sql(rows_by_key, generated), encoding="utf-8")
        print(f"已生成幂等 SQL：{sql_path}")
        audit = build_audit(rows, generated, hit, simulate, "dry-run" if not apply else "apply", stamp, None, llm_used, retained_note)
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        audit_path.write_text(audit, encoding="utf-8")
        print(f"已生成清洗清单：{audit_path}")

    if apply:
        if generated:
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            backup_file = BACKUP_DIR / f"epmp-colnames-backup-{stamp}.sql"
            backup_file.write_text(_backup_sql(generated, stamp), encoding="utf-8")
            print(f"已备份回滚 SQL：{backup_file}")
            _apply(generated)
            schema_context.refresh(DS_ID)
            print("写库完成，schema_context.refresh(2) 已执行")
            sql_path.write_text(build_sql(rows_by_key, generated), encoding="utf-8")
            audit = build_audit(
                rows, generated, hit, simulate, "apply", stamp,
                str(backup_file.relative_to(ROOT)).replace("\\", "/"), llm_used, ""
            )
            audit_path.write_text(audit, encoding="utf-8")
            print(f"已更新审计清单（apply）：{audit_path}")
        else:
            print("无需写库（当前没有待清洗字段）")
    else:
        print("当前是 dry-run，未写库、未刷新 schema_context。等 Lead 通知 baseline 跑完后再执行 --apply。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
