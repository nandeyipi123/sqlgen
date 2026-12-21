"""O7：构建 EPMP 表 JOIN 关系图谱（离线脚本，幂等）。

数据来源：
1. 平台库 ds_id=2 所有 `enabled=1` 的 `t_sql_example`（真实业务案例）
2. `seed/epmp/examples-v2.sql`（存量案例 SQL 文件，和库内案例去重合并）
3. `import/epmp/raw/epmp_keys.json`（索引信息：唯一键用于推断 N:1 / 1:N，且作关联键索引证据）
4. 人工高危规则 `MANUAL_RELATIONS`（桥接表、复合键、1:N 防翻倍、缺列反查常用关联等）

用 sqlglot 从案例 SQL 中提取「表间等值连接对」（JOIN ON / WHERE / 相关子查询里的
`a.col = b.col`），按表对统计 support（多少条**去重后的启用案例**用到该表对）；
只保留：两边表都在核心池（pool_status=1）、两边关联字段都已审核且未弃用（review_status in 1,3
且 is_deprecated=0）的关系；并且：
- `m_p_code`（通用代码表）不进图谱：枚举翻译统一走 GENERATE 规则 11 的
  `LEFT JOIN m_p_code ON code_type='...' AND value=<表>.<字段>`；
- `m_c_meter ↔ m_c_mp` 的错误直连（`m_c_meter.mp_id`）显式排除：必须经 `m_c_meter_mp_rela` 桥接；
- 自动边要求 support ≥ `MIN_AUTO_SUPPORT`（默认 2）；support=1 的弱证据边不进图谱
  （常用高危 1 支持关系由人工规则兜底）。

用法（在 server/ 目录）：

    uv run python -m app.tools.build_join_graph                      # dry-run：只打印统计
    uv run python -m app.tools.build_join_graph --apply             # 写 seed/epmp/join-graph.json 及 app/data 打包副本
    uv run python -m app.tools.build_join_graph --apply --output xx.json
    uv run python -m app.tools.build_join_graph --min-support 1     # 放宽自动边阈值（调试）

幂等：相同输入（案例/字典/索引/人工规则）重复运行输出完全一致（无时间戳）；
人工可直接编辑 `seed/epmp/join-graph.json`：`source: "manual"` 的关系重建时保留（同表对以人工为准），
`verified: false` 的关系运行时忽略、重建时也不会被自动边补回。
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import sqlglot
from sqlglot import exp

logger = logging.getLogger(__name__)

# server/app/tools/build_join_graph.py -> 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[3]
GRAPH_PATH = PROJECT_ROOT / "seed" / "epmp" / "join-graph.json"
# 随 `COPY app ./app` 打包进容器的一份副本，运行时路径回退用
PACKAGED_GRAPH_PATH = PROJECT_ROOT / "server" / "app" / "data" / "epmp-join-graph.json"
EXAMPLES_SQL_PATH = PROJECT_ROOT / "seed" / "epmp" / "examples-v2.sql"
KEYS_PATH = PROJECT_ROOT / "import" / "epmp" / "raw" / "epmp_keys.json"

DS_ID = 2
DS_SCHEMA = "epmp_mock"
# 兼容的库名集合（本地结构库 epmp_mock + 生产真实库名 epmp）
DS_SCHEMAS = ("epmp_mock", "epmp")

# 自动边最低证据数：>=2 条案例用到才进图谱（弱证据 1 条由人工规则兜底）
MIN_AUTO_SUPPORT = 2

# 不进图谱的表：通用代码表 m_p_code（枚举翻译统一走模板规则 11 的 LEFT JOIN m_p_code）
EXCLUDED_TABLES = frozenset({"m_p_code"})

# 明确禁止的直连（错误反模式）：必须走桥接表 m_c_meter_mp_rela
BANNED_TABLE_PAIRS = frozenset({frozenset({"m_c_meter", "m_c_mp"})})

# 1 跳桥接候选表：
# - 指定桥接表（*_rela，纯关系表）：专用于连接"本应经桥接表"的表对（如 m_c_mp ↔ m_c_meter）；
# - 枢纽表（hub：m_c_mp / m_c_cons / m_c_meter）：仅用于把 S 中"还没连通"的表接起来
#   （如 S 含 客户+台区 时补 m_c_mp；S 含 应收+计量点 时补 m_c_cons）。
# 不在本列表的表（如多行从表 m_c_meter_read、父表 m_a_pay_flow 等）不会被自动补入，
# 避免把无关多行从表塞进 prompt 导致行翻倍或路径误导。
BRIDGE_TABLES: tuple[str, ...] = (
    # --- 指定桥接表（*_rela）---
    "m_c_meter_mp_rela",  # 计量点 ↔ 电能表
    "m_c_cons_contact_rela",  # 客户 ↔ 联系方式
    "m_c_cons_cert_rela",  # 客户 ↔ 证件
    "m_c_fc_proinfo_gc_rela",  # 发电项目 ↔ 发电客户
    "m_c_fc_gn_mp_rela",  # 并网点 ↔ 计量点
    # --- 枢纽表（仅补跨连通分量的表）---
    "m_c_cons",  # 客户：缴费/应收 ↔ 计量点/台区等
    "m_c_mp",  # 计量点：客户 ↔ 台区/线路/抄表段
    "m_c_meter",  # 电能表：客户 ↔ 抄表示数
)

# ---------------------------------------------------------------------------
# 人工高危规则（文档 O7 + 盲测集高频跨表路径；均经过核心池/已审核字段校验）
# - leftTable/rightTable/on 必填；keys 缺省时从 on 解析（left.col = right.col [AND ...]）
# - 同表对以人工规则为准（卡氏度/备注/关联键不会被自动边覆盖）；support 仍按案例证据刷新
# ---------------------------------------------------------------------------
MANUAL_RELATIONS: list[dict] = [
    # ---------- 组织 / 客户档案 ----------
    {
        "leftTable": "m_c_cons",
        "rightTable": "ac_org",
        "on": "m_c_cons.org_no = ac_org.id",
        "cardinality": "N:1",
        "note": "县公司层级可用 LEFT(org_no, 7) = ac_org.id；展示单位名称取 ac_org.name，禁止按名称 LIKE 过滤",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_c_cust",
        "on": "m_c_cons.cust_id = m_c_cust.id",
        "cardinality": "N:1",
        "note": "客户资料（法人/注册资本/企业规模等）在 m_c_cust，经 cust_id 关联",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_c_sp",
        "on": "m_c_cons.id = m_c_sp.cons_id",
        "cardinality": "1:N",
        "note": "受电点经 cons_id 关联客户；一个客户可有多个受电点",
    },
    {
        "leftTable": "m_c_sp",
        "rightTable": "m_c_mp",
        "on": "m_c_sp.id = m_c_mp.sp_id",
        "cardinality": "1:N",
        "note": "计量点经 sp_id 关联受电点",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_c_mp",
        "on": "m_c_cons.id = m_c_mp.cons_id",
        "cardinality": "1:N",
        "note": "一个客户可能有多个计量点，按户取线路/台区时请先按 cons_id 聚合（如 MAX(line_id), MAX(tg_id)）防止行翻倍",
    },
    {
        "leftTable": "m_c_mp",
        "rightTable": "m_c_meter_mp_rela",
        "on": "m_c_mp.id = m_c_meter_mp_rela.mp_id",
        "cardinality": "1:N",
        "note": "计量点到电能表必须经 m_c_meter_mp_rela 桥接，不要直接用 m_c_meter.mp_id",
    },
    {
        "leftTable": "m_c_meter",
        "rightTable": "m_c_meter_mp_rela",
        "on": "m_c_meter.id = m_c_meter_mp_rela.meter_id",
        "cardinality": "1:N",
        "note": "电能表与计量点关系表（桥接表）；一表可对应多个计量点，按计量点取表时注意行数",
    },
    {
        "leftTable": "m_c_meter",
        "rightTable": "m_c_meter_read",
        "on": "m_c_meter.id = m_c_meter_read.meter_id",
        "cardinality": "1:N",
        "note": "一块电表有多条历史抄表记录，取最后抄表日期/示数时请先按 meter_id 聚合（如 MAX(mr_date)）",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_c_meter",
        "on": "m_c_cons.id = m_c_meter.cons_id",
        "cardinality": "1:N",
        "note": "电能表可直接按 cons_id 关联客户（缺列反查场景）；需要计量点信息时走 m_c_meter_mp_rela / m_c_mp",
    },
    {
        "leftTable": "m_c_meter",
        "rightTable": "m_d_meter",
        "on": "m_c_meter.id = m_d_meter.id",
        "cardinality": "1:1",
        "note": "运行电能表（m_c_meter）与电能表信息（m_d_meter）按 id 对应（取 cur_status_code / cpu_type 等）",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_c_cons_contact_rela",
        "on": "m_c_cons.id = m_c_cons_contact_rela.cons_id",
        "cardinality": "1:N",
        "note": "一户可有多条联系方式（1:N），按户输出时须 GROUP_CONCAT 或先聚合，防止一户多行",
    },
    {
        "leftTable": "m_c_cons_contact_rela",
        "rightTable": "m_c_contact",
        "on": "m_c_cons_contact_rela.contact_id = m_c_contact.id",
        "cardinality": "N:1",
        "note": "联系方式关系表 → 联系信息；同一联系信息可被多户共用",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_c_cons_cert_rela",
        "on": "m_c_cons.id = m_c_cons_cert_rela.cons_id",
        "cardinality": "1:N",
        "note": "一户可有多份证件（1:N），按户输出时须聚合防重复",
    },
    {
        "leftTable": "m_c_cons_cert_rela",
        "rightTable": "m_c_cert",
        "on": "m_c_cons_cert_rela.cert_id = m_c_cert.id",
        "cardinality": "N:1",
        "note": "证件关系表 → 证件（证件生效/到期日期在 m_c_cert）",
    },
    # ---------- 抄表段 / 台区 / 线路 / 变压器 ----------
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_r_sect",
        "on": "m_c_cons.mr_sect_no = m_r_sect.id",
        "cardinality": "N:1",
        "note": "客户所属抄表段",
    },
    {
        "leftTable": "m_c_mp",
        "rightTable": "m_r_sect",
        "on": "m_c_mp.mr_sect_no = m_r_sect.id",
        "cardinality": "N:1",
        "note": "计量点所属抄表段；按户取线路/台区优先走 m_c_mp",
    },
    {
        "leftTable": "m_c_mp",
        "rightTable": "m_g_tg",
        "on": "m_c_mp.tg_id = m_g_tg.id",
        "cardinality": "N:1",
        "note": "计量点所属台区；按户取台区时先按 cons_id 聚合防翻倍",
    },
    {
        "leftTable": "m_c_mp",
        "rightTable": "m_g_line",
        "on": "m_c_mp.line_id = m_g_line.id",
        "cardinality": "N:1",
        "note": "计量点所属线路；按户取线路时先按 cons_id 聚合防翻倍",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_g_tran",
        "on": "m_c_cons.id = m_g_tran.cons_id",
        "cardinality": "1:N",
        "note": "变压器经 cons_id 关联客户（首次运行日期 frst_run_date、铭牌容量 plate_cap 在 m_g_tran）",
    },
    {
        "leftTable": "m_g_tran",
        "rightTable": "m_g_tg",
        "on": "m_g_tran.tg_id = m_g_tg.id",
        "cardinality": "N:1",
        "note": "变压器所属台区",
    },
    # ---------- 电价 / 电费 / 应收 / 收费 ----------
    {
        "leftTable": "m_c_mp",
        "rightTable": "m_c_cons_prc",
        "on": "m_c_mp.tariff_id = m_c_cons_prc.id",
        "cardinality": "N:1",
        "note": "计量点执行电价：m_c_mp.tariff_id = m_c_cons_prc.id",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_c_cons_prc",
        "on": "m_c_cons.id = m_c_cons_prc.cons_id",
        "cardinality": "1:N",
        "note": "用户电价按 cons_id 关联客户；一户可能多条电价记录，取当前电价时注意去重",
    },
    {
        "leftTable": "m_c_cons_prc",
        "rightTable": "m_e_cat_prc",
        "on": "m_c_cons_prc.prc_code = m_e_cat_prc.prc_code",
        "cardinality": "N:1",
        "note": "目录电价按 prc_code 关联；若同时有 para_vn 建议双键（para_vn + prc_code）",
    },
    {
        "leftTable": "m_e_cons_prc_amt_arc",
        "rightTable": "m_e_cat_prc",
        "on": "m_e_cons_prc_amt_arc.para_vn = m_e_cat_prc.para_vn AND m_e_cons_prc_amt_arc.prc_code = m_e_cat_prc.prc_code",
        "cardinality": "N:1",
        "note": "目录电价必须双键关联（para_vn + prc_code）；只按 prc_code 可能串版本",
    },
    {
        "leftTable": "m_e_cons_snap_arc",
        "rightTable": "m_e_cons_prc_amt_arc",
        "on": "m_e_cons_snap_arc.id = m_e_cons_prc_amt_arc.calc_id",
        "cardinality": "1:N",
        "note": "用电客户快照归档 → 用户电价电费归档（calc_id）；按户汇总时注意账期过滤与聚合",
    },
    {
        "leftTable": "m_e_cons_prc_amt_arc",
        "rightTable": "m_e_kwh_amt_arc",
        "on": "m_e_cons_prc_amt_arc.id = m_e_kwh_amt_arc.prc_amt_id",
        "cardinality": "1:N",
        "note": "电度电费归档按 prc_amt_id 关联用户电价电费归档",
    },
    {
        "leftTable": "m_c_cons_prc_tactic",
        "rightTable": "m_c_cons",
        "on": "m_c_cons_prc_tactic.cons_id = m_c_cons.id",
        "cardinality": "N:1",
        "note": "用户定价策略按 cons_id 关联客户",
    },
    {
        "leftTable": "m_c_cons_prc_tactic",
        "rightTable": "m_c_sp",
        "on": "m_c_cons_prc_tactic.sp_id = m_c_sp.id",
        "cardinality": "N:1",
        "note": "用户定价策略按 sp_id 关联受电点",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_a_rcvbl_flow",
        "on": "m_c_cons.cons_no = m_a_rcvbl_flow.cons_no",
        "cardinality": "1:N",
        "note": "应收电费现表；查历史欠费须现表 id NOT IN 归档表 + UNION ALL 归档表（m_a_rcvbl_flow_arc）去重",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_a_rcvbl_flow_arc",
        "on": "m_c_cons.cons_no = m_a_rcvbl_flow_arc.cons_no",
        "cardinality": "1:N",
        "note": "应收电费归档表（无 org_no，组织过滤走 m_c_cons.org_no）；与现表 UNION ALL 时注意去重",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_a_acct_bal",
        "on": "m_c_cons.cons_no = m_a_acct_bal.cons_no",
        "cardinality": "1:N",
        "note": "账户余额（钱包）；一户可能多条余额记录，按户取 prepay_bal 时先聚合（如 SUM）",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_a_pay_flow",
        "on": "m_c_cons.cons_no = m_a_pay_flow.cons_no",
        "cardinality": "1:N",
        "note": "收费记录（缴费流水）；按 charge_ym / charge_date 过滤，一户多笔缴费注意聚合",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_a_rcved_flow",
        "on": "m_c_cons.cons_no = m_a_rcved_flow.cons_no",
        "cardinality": "1:N",
        "note": "实收电费信息按户号关联；一户多条实收记录，汇总时先聚合",
    },
    {
        "leftTable": "m_c_cons",
        "rightTable": "m_a_prepay_flow",
        "on": "m_c_cons.cons_no = m_a_prepay_flow.cons_no",
        "cardinality": "1:N",
        "note": "预收电费信息按户号关联；prepay_date 为 YYYYMMDD 字符串（如 '20260201'），汇总时先聚合",
    },
    {
        "leftTable": "m_a_pay_flow",
        "rightTable": "m_a_rcved_flow",
        "on": "m_a_pay_flow.id = m_a_rcved_flow.charge_id",
        "cardinality": "1:N",
        "note": "收费记录 → 实收电费信息（charge_id）",
    },
    {
        "leftTable": "m_a_pay_flow",
        "rightTable": "m_a_prepay_flow",
        "on": "m_a_pay_flow.id = m_a_prepay_flow.charge_id",
        "cardinality": "1:N",
        "note": "收费记录 → 预收电费信息（charge_id）",
    },
    {
        "leftTable": "m_a_pay_flow",
        "rightTable": "m_a_pc_tran",
        "on": "m_a_pay_flow.id = m_a_pc_tran.charge_id",
        "cardinality": "1:N",
        "note": "收费记录 → 缴费终端流水（charge_id）",
    },
    # ---------- 发电客户 / 并网点 / 项目 ----------
    {
        "leftTable": "m_c_fc_gc",
        "rightTable": "m_c_fc_gn",
        "on": "m_c_fc_gc.id = m_c_fc_gn.gc_id",
        "cardinality": "1:N",
        "note": "发电客户 → 发电公共连接点（并网点）；一个发电客户可有多个并网点",
    },
    {
        "leftTable": "m_c_fc_gn",
        "rightTable": "m_g_tg",
        "on": "m_c_fc_gn.tg_id = m_g_tg.id",
        "cardinality": "N:1",
        "note": "发电公共连接点所属台区",
    },
    {
        "leftTable": "m_c_fc_gn",
        "rightTable": "m_g_line",
        "on": "m_c_fc_gn.line_id = m_g_line.id",
        "cardinality": "N:1",
        "note": "发电公共连接点所属线路",
    },
    {
        "leftTable": "m_c_fc_gc",
        "rightTable": "m_c_fc_proinfo_gc_rela",
        "on": "m_c_fc_gc.id = m_c_fc_proinfo_gc_rela.gc_id",
        "cardinality": "1:N",
        "note": "发电客户与项目关系（桥接表）；多项目对应多发电客户，注意聚合",
    },
    {
        "leftTable": "m_c_fc_proinfo",
        "rightTable": "m_c_fc_proinfo_gc_rela",
        "on": "m_c_fc_proinfo.id = m_c_fc_proinfo_gc_rela.proinfo_id",
        "cardinality": "1:N",
        "note": "发电项目与客户关系（桥接表）；一个项目可对应多个发电客户",
    },
    {
        "leftTable": "m_c_fc_gc",
        "rightTable": "m_c_fc_mechanism",
        "on": "m_c_fc_gc.id = m_c_fc_mechanism.gc_id",
        "cardinality": "1:N",
        "note": "发电用户机制信息按 gc_id 关联发电客户",
    },
    {
        "leftTable": "m_c_fc_gn",
        "rightTable": "m_c_fc_gn_mp_rela",
        "on": "m_c_fc_gn.id = m_c_fc_gn_mp_rela.gn_id",
        "cardinality": "1:N",
        "note": "并网点与计量点关系（桥接表）",
    },
    {
        "leftTable": "m_c_fc_gn_mp_rela",
        "rightTable": "m_c_mp",
        "on": "m_c_fc_gn_mp_rela.mp_id = m_c_mp.id",
        "cardinality": "N:1",
        "note": "并网点计量点关系 → 计量点",
    },
    {
        "leftTable": "m_c_fc_gc",
        "rightTable": "m_r_sect",
        "on": "m_c_fc_gc.mr_sect_no = m_r_sect.id",
        "cardinality": "N:1",
        "note": "发电客户所属抄表段",
    },
    {
        "leftTable": "m_c_fc_gc",
        "rightTable": "ac_org",
        "on": "m_c_fc_gc.org_no = ac_org.id",
        "cardinality": "N:1",
        "note": "发电客户所属单位（org_no = ac_org.id）",
    },
    # ---------- 快照归档 / 计量点组织 ----------
    {
        "leftTable": "m_e_cons_snap_arc",
        "rightTable": "ac_org",
        "on": "m_e_cons_snap_arc.org_no = ac_org.id",
        "cardinality": "N:1",
        "note": "用电客户快照归档按 org_no 关联组织",
    },
    {
        "leftTable": "m_e_cons_snap_arc",
        "rightTable": "m_r_sect",
        "on": "m_e_cons_snap_arc.mr_sect_no = m_r_sect.id",
        "cardinality": "N:1",
        "note": "用电客户快照归档所属抄表段",
    },
    {
        "leftTable": "m_c_mp",
        "rightTable": "ac_org",
        "on": "m_c_mp.org_no = ac_org.id",
        "cardinality": "N:1",
        "note": "计量点所属单位（org_no = ac_org.id）",
    },
]

# 1:N 从表防翻倍提示（S 命中该表且 |S| >= 2 时附在关系段后）
MULTI_ROW_TABLES: dict[str, str] = {
    "m_c_mp": "一个客户可能有多个计量点，按户取线路/台区时请先按 cons_id 聚合（如 MAX(line_id), MAX(tg_id)）防止行翻倍",
    "m_c_meter_read": "一块电表有多条历史抄表记录，取最后抄表日期/示数时请先按 meter_id 聚合（如 MAX(mr_date)）",
    "m_a_rcvbl_flow": "应收电费现表，查历史欠费须与 m_a_rcvbl_flow_arc 去重 UNION ALL 合并",
    "m_a_rcvbl_flow_arc": "应收电费归档表（无 org_no），与现表 UNION ALL 去重合并；组织过滤走 m_c_cons.org_no",
    "m_c_meter_mp_rela": "计量点-电能表关系表（桥接）；一表可对应多个计量点，按计量点聚合取表时注意行数",
    "m_c_cons_contact_rela": "一户可有多条联系方式（1:N），按户输出须 GROUP_CONCAT 聚合防一户多行",
    "m_c_cons_cert_rela": "一户可有多份证件（1:N），按户输出须聚合防重复",
    "m_a_pay_flow": "一户可有多笔缴费记录；按户汇总时注意 SUM 聚合，按 charge_ym / charge_date 过滤",
    "m_a_rcved_flow": "一户可有多条实收记录；按户汇总时先聚合",
    "m_a_prepay_flow": "一户可有多条预收记录；按户汇总时先聚合",
    "m_a_acct_bal": "一户可能有多条账户余额记录；按户取 prepay_bal 时先聚合",
    "m_c_sp": "一个客户可有多个受电点，按户输出时注意行数",
    "m_c_cons_prc": "一户可能有多条用户电价记录，取当前电价时注意去重",
    "m_c_cons_prc_tactic": "一户可有多个定价策略，按需去重",
    "m_c_fc_proinfo_gc_rela": "项目与发电客户多对多关系（桥接表），注意聚合防重复",
    "m_e_cons_prc_amt_arc": "一户多期电价电费归档；按户汇总时注意账期过滤与聚合",
}


# ---------- SQL 解析：提取表间等值连接对 ----------
def _direct_tables(select_expr: exp.Select) -> list[exp.Table]:
    """当前 SELECT 直接 FROM/JOIN 的表（不含子查询内部的表）。"""
    tables: list[exp.Table] = []
    from_expr = select_expr.args.get("from_") or select_expr.args.get("from")
    nodes: list = []
    if from_expr is not None:
        nodes.extend(from_expr.find_all(exp.Table))
    for join in select_expr.args.get("joins") or []:
        nodes.extend(join.find_all(exp.Table))
    for table in nodes:
        # 只取直接属于当前 SELECT 的表；子查询里的表留给子查询自己的 scope
        if table.find_ancestor(exp.Select) is select_expr and table.name:
            tables.append(table)
    return tables


def _resolve_column(
    column: exp.Column, column_owners: dict[str, set[str]]
) -> tuple[str, str] | None:
    """把 `exp.Column` 解析成 `(表名, 字段名)`（小写）；解析不了返回 None。

    规则：有表别名 → 当前/外层 scope 的 alias→table；无别名 → 当前 scope 只有一张表就用它，
    否则用字段归属（`column_owners`，字段字典）唯一匹配；仍不唯一则放弃。
    """
    name = (column.name or "").lower()
    if not name:
        return None
    alias = (column.table or "").lower()
    select_expr = column.find_ancestor(exp.Select)
    depth = 0
    while select_expr is not None and depth < 6:
        tables = _direct_tables(select_expr)
        alias_map: dict[str, str] = {}
        for table in tables:
            table_name = (table.name or "").lower()
            if not table_name:
                continue
            alias_map[(table.alias_or_name or table_name).lower()] = table_name
            alias_map.setdefault(table_name, table_name)
        if alias:
            if alias in alias_map:
                return alias_map[alias], name
        else:
            names = set(alias_map.values())
            if len(names) == 1:
                return next(iter(names)), name
            owners = [t for t in names if name in column_owners.get(t, set())]
            if len(owners) == 1:
                return owners[0], name
        # 相关子查询：继续向外层 SELECT 找别名
        select_expr = select_expr.find_ancestor(exp.Select)
        depth += 1
    return None


def extract_join_pairs(sql: str, column_owners: dict[str, set[str]] | None = None) -> set[tuple[str, str, str, str]]:
    """从一条 SQL 里提取表间等值连接对 `(t1, c1, t2, c2)`（表名/字段名小写，按表名排序）。

    覆盖 JOIN ... ON、WHERE、相关子查询里的 `a.col = b.col`；同表等值（过滤）与
    字段=常量不算；解析失败返回空集合（不抛异常）。
    """
    owners = column_owners or {}
    pairs: set[tuple[str, str, str, str]] = set()
    try:
        tree = sqlglot.parse_one(sql or "", dialect="mysql")
    except Exception:  # noqa: BLE001 - 单条 SQL 解析失败不影响整批
        return pairs
    if tree is None:
        return pairs
    for eq in tree.find_all(exp.EQ):
        left, right = eq.this, eq.expression
        if not isinstance(left, exp.Column) or not isinstance(right, exp.Column):
            continue
        left_resolved = _resolve_column(left, owners)
        right_resolved = _resolve_column(right, owners)
        if left_resolved is None or right_resolved is None:
            continue
        (left_table, left_col), (right_table, right_col) = left_resolved, right_resolved
        if not left_table or not right_table or left_table == right_table:
            continue
        if left_table < right_table or (left_table == right_table and left_col <= right_col):
            pairs.add((left_table, left_col, right_table, right_col))
        else:
            pairs.add((right_table, right_col, left_table, left_col))
    return pairs


def mine_pairs(
    sqls: list[str], column_owners: dict[str, set[str]] | None = None
) -> tuple[dict[tuple[str, str, str, str], int], dict[tuple[str, str], int]]:
    """统计 key-pair 出现次数与「表对」出现次数（每条 SQL 只计 1 次）。"""
    key_counts: Counter[tuple[str, str, str, str]] = Counter()
    pair_support: Counter[tuple[str, str]] = Counter()
    for sql in sqls:
        pairs = extract_join_pairs(sql, column_owners)
        table_pairs: set[tuple[str, str]] = set()
        for t1, c1, t2, c2 in pairs:
            key_counts[(t1, c1, t2, c2)] += 1
            table_pairs.add((t1, t2) if t1 <= t2 else (t2, t1))
        for table_pair in table_pairs:
            pair_support[table_pair] += 1
    return dict(key_counts), dict(pair_support)


def _canonical_pair(left: str, right: str) -> tuple[str, str]:
    return (left, right) if left <= right else (right, left)


_KEY_EQ_RE = re.compile(
    r"([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*=\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)"
)


def parse_keys_from_on(on: str, left_table: str, right_table: str) -> list[tuple[str, str]]:
    """从 `left.col = right.col [AND ...]` 解析 `(left_col, right_col)`。"""
    keys: list[tuple[str, str]] = []
    for t1, c1, t2, c2 in _KEY_EQ_RE.findall(on or ""):
        t1, t2 = t1.lower(), t2.lower()
        c1, c2 = c1.lower(), c2.lower()
        if t1 == left_table and t2 == right_table:
            keys.append((c1, c2))
        elif t1 == right_table and t2 == left_table:
            keys.append((c2, c1))
    return keys


def _relation_keys(rule: dict, left: str, right: str, on: str) -> list[tuple[str, str]]:
    """优先用 rule["keys"]；否则从 on 解析。"""
    raw_keys = rule.get("keys")
    keys: list[tuple[str, str]] = []
    if isinstance(raw_keys, list):
        for item in raw_keys:
            if isinstance(item, dict):
                left_col = str(item.get("left") or "").strip().lower()
                right_col = str(item.get("right") or "").strip().lower()
                if left_col and right_col:
                    keys.append((left_col, right_col))
            elif isinstance(item, (list, tuple)) and len(item) == 2:
                keys.append((str(item[0]).lower(), str(item[1]).lower()))
    if not keys:
        keys = parse_keys_from_on(on, left, right)
    return keys


def _normalize_rule(rule: dict) -> tuple[str, str, str, list[tuple[str, str]], dict] | None:
    """把人工规则 dict 规范化成 (left, right, on, keys, meta)；字段不全返回 None。"""
    if not isinstance(rule, dict):
        return None
    left = str(rule.get("leftTable") or rule.get("left_table") or "").strip().lower()
    right = str(rule.get("rightTable") or rule.get("right_table") or "").strip().lower()
    on = str(rule.get("on") or "").strip()
    if not left or not right or not on or left == right:
        return None
    keys = _relation_keys(rule, left, right, on)
    meta = {
        "cardinality": str(rule.get("cardinality") or "N:1").strip() or "N:1",
        "note": str(rule.get("note") or "").strip(),
        "verified": rule.get("verified", True) is not False,
        "source": str(rule.get("source") or "manual").strip() or "manual",
        "support": int(rule.get("support") or 0),
    }
    return left, right, on, keys, meta


def _keys_valid(
    left: str,
    right: str,
    keys: list[tuple[str, str]],
    core_tables: set[str],
    reviewed_columns: dict[str, set[str]],
) -> bool:
    """校验：两表在核心池、每个关联键两边字段都已审核且未弃用。"""
    if left not in core_tables or right not in core_tables:
        return False
    if not keys:
        return False
    for left_col, right_col in keys:
        if left_col not in reviewed_columns.get(left, set()):
            return False
        if right_col not in reviewed_columns.get(right, set()):
            return False
    return True


def _on_text(left: str, right: str, keys: list[tuple[str, str]]) -> str:
    return " AND ".join(f"{left}.{left_col} = {right}.{right_col}" for left_col, right_col in keys)


def _infer_cardinality(
    left: str,
    left_col: str,
    right: str,
    right_col: str,
    unique_columns: set[tuple[str, str]],
) -> tuple[str, bool]:
    """按唯一索引推断基数：右键唯一→N:1；左键唯一→1:N；都唯一→1:1；否则按 N:1（待人工确认）。"""
    left_unique = (left, left_col) in unique_columns
    right_unique = (right, right_col) in unique_columns
    if left_unique and right_unique:
        return "1:1", True
    if right_unique:
        return "N:1", True
    if left_unique:
        return "1:N", True
    return "N:1", False


def build_graph(
    sqls: list[str],
    *,
    core_tables: set[str],
    reviewed_columns: dict[str, set[str]],
    unique_columns: set[tuple[str, str]] | None = None,
    indexed_columns: set[tuple[str, str]] | None = None,
    manual_rules: list[dict] | None = None,
    existing_relations: list[dict] | None = None,
    multi_row_tables: dict[str, str] | None = None,
    min_auto_support: int = MIN_AUTO_SUPPORT,
    ds_schema: str = DS_SCHEMA,
    ds_id: int = DS_ID,
    ds_schemas: list[str] | tuple[str, ...] | None = None,
) -> dict:
    """纯函数：从案例 SQL + 人工规则构建图谱 JSON（不连 DB，便于单测）。

    输入：
        sqls: 去重后的案例 SQL 列表
        core_tables: 核心池表名（小写）
        reviewed_columns: {表名(小写): {已审核字段(小写)}}
        unique_columns / indexed_columns: epmp_keys.json 推出的唯一键 / 索引字段集合
        manual_rules: 内置人工规则（MANUAL_RELATIONS）；不传用默认常量
        existing_relations: 现有 join-graph.json 里的 relations（保留人工增删改：
            `source != "auto"` 视为人工；`verified: false` 视为人工禁用，且阻止自动边补回）
        multi_row_tables: 防翻倍提示表；不传用默认常量
        min_auto_support: 自动边最低 support
    输出：可直接写入 `seed/epmp/join-graph.json` 的 dict（确定性、幂等）。
    """
    core_tables = {str(table).lower() for table in (core_tables or set())}
    reviewed = {
        str(table).lower(): {str(column).lower() for column in columns}
        for table, columns in (reviewed_columns or {}).items()
    }
    unique = {(str(t).lower(), str(c).lower()) for t, c in (unique_columns or set())}
    indexed = {(str(t).lower(), str(c).lower()) for t, c in (indexed_columns or set())}
    manual_list = MANUAL_RELATIONS if manual_rules is None else manual_rules
    multi_row = MULTI_ROW_TABLES if multi_row_tables is None else multi_row_tables

    # 1) 案例子句挖掘：key-pair 次数 + 表对 support
    key_counts, pair_support = mine_pairs(sqls or [], reviewed)

    # 2) 人工规则：现有 JSON 中的人工关系优先（保留人工改动），再补内置规则
    manual_relations: list[dict] = []
    manual_pairs: set[tuple[str, str]] = set()
    disabled_pairs: set[tuple[str, str]] = set()
    dropped_manual: list[str] = []

    for raw in existing_relations or []:
        if not isinstance(raw, dict) or str(raw.get("source") or "manual").strip() == "auto":
            continue
        normalized = _normalize_rule(raw)
        if normalized is None:
            dropped_manual.append(f"invalid:{str(raw)[:80]}")
            continue
        left, right, on, keys, meta = normalized
        pair = _canonical_pair(left, right)
        if not meta["verified"]:
            disabled_pairs.add(pair)
            continue
        if not _keys_valid(left, right, keys, core_tables, reviewed):
            dropped_manual.append(f"{left}<->{right}（表不在核心池或字段未审核）")
            continue
        mined_support = pair_support.get(pair, 0)
        support = mined_support if mined_support else meta["support"]
        manual_relations.append(
            {
                "leftTable": left,
                "rightTable": right,
                "on": on,
                "keys": [{"left": lc, "right": rc} for lc, rc in keys],
                "cardinality": meta["cardinality"],
                "note": meta["note"],
                "support": support,
                "verified": True,
                "source": "manual",
                "keyIndexed": all(
                    (left, lc) in indexed and (right, rc) in indexed for lc, rc in keys
                ),
            }
        )
        manual_pairs.add(pair)

    for raw in manual_list:
        normalized = _normalize_rule(raw)
        if normalized is None:
            dropped_manual.append(f"invalid:{str(raw)[:80]}")
            continue
        left, right, on, keys, meta = normalized
        pair = _canonical_pair(left, right)
        if pair in manual_pairs or pair in disabled_pairs:
            continue
        if not _keys_valid(left, right, keys, core_tables, reviewed):
            dropped_manual.append(f"{left}<->{right}（表不在核心池或字段未审核）")
            continue
        support = pair_support.get(pair, 0) if sqls else int(meta["support"] or 0)
        manual_relations.append(
            {
                "leftTable": left,
                "rightTable": right,
                "on": on,
                "keys": [{"left": lc, "right": rc} for lc, rc in keys],
                "cardinality": meta["cardinality"],
                "note": meta["note"],
                "support": support,
                "verified": True,
                "source": "manual",
                "keyIndexed": all(
                    (left, lc) in indexed and (right, rc) in indexed for lc, rc in keys
                ),
            }
        )
        manual_pairs.add(pair)

    # 3) 自动边：按表对聚合，support >= min_auto_support；排除 m_p_code / 禁用直连 / 已人工覆盖
    key_by_pair: dict[tuple[str, str], list[tuple[str, str, int]]] = defaultdict(list)
    for (t1, c1, t2, c2), count in sorted(key_counts.items()):
        table_pair = _canonical_pair(t1, t2)
        # 已按表名排序存储：t1 为 left 表名，keys 方向 (left_col, right_col)
        key_by_pair[table_pair].append((c1, c2, count))

    auto_relations: list[dict] = []
    stats_auto = {"excluded": 0, "banned": 0, "belowSupport": 0, "invalid": 0}
    for table_pair in sorted(pair_support):
        left, right = table_pair
        support = pair_support[table_pair]
        if left in EXCLUDED_TABLES or right in EXCLUDED_TABLES:
            stats_auto["excluded"] += 1
            continue
        if frozenset({left, right}) in BANNED_TABLE_PAIRS:
            stats_auto["banned"] += 1
            continue
        if table_pair in manual_pairs or table_pair in disabled_pairs:
            continue
        if support < max(int(min_auto_support), 1):
            stats_auto["belowSupport"] += 1
            continue
        keys = [
            (left_col, right_col)
            for left_col, right_col, count in key_by_pair.get(table_pair, [])
            if count >= max(int(min_auto_support), 1)
        ]
        # 同一表对若只有「互相不同」的弱 key（各自 < 阈值）→ 不拼凑，跳过
        if not keys:
            stats_auto["belowSupport"] += 1
            continue
        if not _keys_valid(left, right, keys, core_tables, reviewed):
            stats_auto["invalid"] += 1
            continue
        if len(keys) == 1:
            cardinality, confirmed = _infer_cardinality(
                left, keys[0][0], right, keys[0][1], unique
            )
        else:
            cardinality, confirmed = "N:1", False
        note = f"由 {support} 条启用案例提炼"
        if not confirmed:
            note += "；唯一性未在索引中确认，按 N:1 展示，使用前请核对基数"
        auto_relations.append(
            {
                "leftTable": left,
                "rightTable": right,
                "on": _on_text(left, right, keys),
                "keys": [{"left": lc, "right": rc} for lc, rc in keys],
                "cardinality": cardinality,
                "note": note,
                "support": support,
                "verified": True,
                "source": "auto",
                "keyIndexed": all(
                    (left, lc) in indexed and (right, rc) in indexed for lc, rc in keys
                ),
            }
        )

    auto_relations.sort(key=lambda item: (-item["support"], item["leftTable"], item["rightTable"]))
    relations = manual_relations + auto_relations

    multi_row = {
        str(table).lower(): str(note)
        for table, note in (multi_row or {}).items()
        if str(note).strip()
    }
    # 1 跳桥接候选：只允许 BRIDGE_TABLES 里的纯关系表（且确实出现在关系里）
    used_tables = {item["leftTable"] for item in relations} | {
        item["rightTable"] for item in relations
    }
    bridge_tables = [table for table in BRIDGE_TABLES if table in used_tables]
    schema_list = [str(item).strip() for item in (ds_schemas or DS_SCHEMAS) if str(item).strip()]
    if ds_schema and ds_schema not in schema_list:
        schema_list.insert(0, ds_schema)
    graph = {
        "version": 1,
        "dsSchema": ds_schema,
        "dsSchemas": schema_list,
        "dsId": int(ds_id),
        "relations": relations,
        "multiRowTables": multi_row,
        "bridgeTables": bridge_tables,
        "meta": {
            "examples": len({sql.strip() for sql in (sqls or []) if sql and sql.strip()}),
            "minedKeyPairs": len(key_counts),
            "minedTablePairs": len(pair_support),
            "manualRelations": len(manual_relations),
            "autoRelations": len(auto_relations),
            "supportTotal": sum(int(item["support"]) for item in relations),
            "droppedManual": len(dropped_manual),
            "droppedAuto": stats_auto["invalid"],
            "excludedTablePairs": stats_auto["excluded"],
            "bannedTablePairs": stats_auto["banned"],
            "belowSupportTablePairs": stats_auto["belowSupport"],
            "minAutoSupport": int(min_auto_support),
        },
    }
    if dropped_manual:
        logger.warning("JOIN 图谱人工规则校验未通过（已丢弃）：%s", dropped_manual)
    return graph


# ---------- 数据加载（DB / 文件） ----------
def _load_db_context() -> tuple[set[str], dict[str, set[str]], list[str]]:
    """读平台库：核心池表、已审核字段、ds2 启用案例 SQL。"""
    from sqlalchemy import select

    from app.core.db import PlatformSession
    from app.models import ColumnDict, SqlExample, TableDict

    with PlatformSession() as db:
        core_tables = {
            row.table_name.lower()
            for row in db.scalars(
                select(TableDict).where(
                    TableDict.ds_id == DS_ID, TableDict.pool_status == 1
                )
            ).all()
        }
        reviewed_columns: dict[str, set[str]] = defaultdict(set)
        for row in db.scalars(select(ColumnDict).where(ColumnDict.ds_id == DS_ID)).all():
            if row.review_status in (1, 3) and not row.is_deprecated:
                reviewed_columns[row.table_name.lower()].add(row.column_name.lower())
        sqls = [
            row.sql_text.strip()
            for row in db.scalars(
                select(SqlExample)
                .where(SqlExample.ds_id == DS_ID, SqlExample.enabled == 1)
                .order_by(SqlExample.id)
            ).all()
            if row.sql_text and row.sql_text.strip()
        ]
    return core_tables, dict(reviewed_columns), sqls


def load_examples_sql_from_file(path: Path | None = None) -> list[str]:
    """从 `seed/epmp/examples-v2.sql` 的 INSERT 语句里取出 sql_text 列表（解析失败返回 []）。"""
    file_path = path or EXAMPLES_SQL_PATH
    if not file_path.exists():
        return []
    try:
        raw = file_path.read_text(encoding="utf-8")
        statements = sqlglot.parse(raw, dialect="mysql")
    except Exception:  # noqa: BLE001 - 文件解析失败不阻断（DB 案例仍可用）
        logger.warning("解析 examples SQL 文件失败：%s", file_path, exc_info=True)
        return []
    sqls: list[str] = []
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
        if "sql_text" not in columns:
            continue
        index = columns.index("sql_text")
        for row in values.expressions:
            cells = getattr(row, "expressions", [])
            if index >= len(cells):
                continue
            cell = cells[index]
            text = str(cell.this) if isinstance(cell, exp.Literal) else ""
            if text and text.strip():
                sqls.append(text.strip())
    return sqls


def load_key_evidence(path: Path | None = None) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """读 epmp_keys.json → (单列唯一键集合, 出现在任一索引中的字段集合)。"""
    file_path = path or KEYS_PATH
    if not file_path.exists():
        logger.warning("缺少 epmp_keys.json（%s），无法推断唯一键/索引证据", file_path)
        return set(), set()
    try:
        rows = json.loads(file_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        logger.warning("读取 epmp_keys.json 失败：%s", file_path, exc_info=True)
        return set(), set()
    indexed: set[tuple[str, str]] = set()
    by_index: dict[tuple[str, str], list[tuple[int, str]]] = defaultdict(list)
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        table = str(row.get("table_name") or "").lower()
        column = str(row.get("column_name") or "").lower()
        index_name = str(row.get("index_name") or "")
        if not table or not column:
            continue
        indexed.add((table, column))
        by_index[(table, index_name)].append((int(row.get("non_unique") or 0), column))
    unique: set[tuple[str, str]] = set()
    for (table, _index_name), parts in by_index.items():
        if len(parts) == 1 and parts[0][0] == 0:
            unique.add((table, parts[0][1]))
    return unique, indexed


def load_existing_relations(path: Path | None = None) -> list[dict]:
    """读现有 join-graph.json 的 relations（人工增删改保留用）。"""
    file_path = path or GRAPH_PATH
    if not file_path.exists():
        return []
    try:
        data = json.loads(file_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        logger.warning("读取现有 join-graph.json 失败，按全新构建：%s", file_path, exc_info=True)
        return []
    relations = data.get("relations") if isinstance(data, dict) else None
    return relations if isinstance(relations, list) else []


# ---------- CLI ----------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="构建 EPMP 表 JOIN 关系图谱（O7）")
    parser.add_argument("--apply", action="store_true", help="写入 join-graph.json（默认 dry-run 只打印）")
    parser.add_argument("--output", default=str(GRAPH_PATH), help="输出路径（默认 seed/epmp/join-graph.json）")
    parser.add_argument("--min-support", type=int, default=MIN_AUTO_SUPPORT, help="自动边最低案例证据数（默认 2）")
    parser.add_argument("--no-examples-file", action="store_true", help="不读 seed/epmp/examples-v2.sql（只挖 DB 案例）")
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    args = build_parser().parse_args(argv)
    output_path = Path(args.output)

    try:
        core_tables, reviewed_columns, db_sqls = _load_db_context()
    except Exception as exc:  # noqa: BLE001 - DB 连不上直接失败提示
        print(f"读取平台库失败，无法构建图谱：{exc}")
        return 1

    file_sqls = [] if args.no_examples_file else load_examples_sql_from_file()
    # 去重（DB 与 examples-v2.sql 大量重叠；同 SQL 只计一次 support）
    sqls = list(dict.fromkeys([*db_sqls, *file_sqls]))
    unique_columns, indexed_columns = load_key_evidence()
    existing = load_existing_relations(output_path)
    graph = build_graph(
        sqls,
        core_tables=core_tables,
        reviewed_columns=reviewed_columns,
        unique_columns=unique_columns,
        indexed_columns=indexed_columns,
        existing_relations=existing,
        min_auto_support=args.min_support,
    )
    meta = graph["meta"]
    manual = [item for item in graph["relations"] if item["source"] == "manual"]
    auto = [item for item in graph["relations"] if item["source"] == "auto"]
    support_positive = [item for item in graph["relations"] if int(item["support"]) > 0]

    print("===== JOIN 图谱构建结果 =====")
    print(f"核心池表：{len(core_tables)}，已审核字段表：{len(reviewed_columns)}，epmp_keys 唯一键：{len(unique_columns)}")
    print(f"案例：DB {len(db_sqls)} 条 + examples-v2.sql {len(file_sqls)} 条 → 去重后 {meta['examples']} 条")
    print(f"挖掘：key-pair {meta['minedKeyPairs']} 个，表对 {meta['minedTablePairs']} 个")
    print(
        f"产出：关系 {len(graph['relations'])} 条（人工 {meta['manualRelations']} / 自动 {meta['autoRelations']}）；"
        f"有案例证据 {len(support_positive)} 条，support 合计 {meta['supportTotal']}"
    )
    print(
        f"剔除：m_p_code 等排除表对 {meta['excludedTablePairs']}，禁用直连 {meta['bannedTablePairs']}，"
        f"证据不足(<{meta['minAutoSupport']}) {meta['belowSupportTablePairs']}，字段/核心池校验失败 "
        f"自动 {meta['droppedAuto']} / 人工 {meta['droppedManual']}"
    )
    print(f"多行表防翻倍提示：{len(graph['multiRowTables'])} 张")
    print("\n-- 人工规则（前 10 条）--")
    for item in manual[:10]:
        print(f"  {item['leftTable']}.{item['on'].split(' = ')[0].split('.')[-1]} … {item['on']}（{item['cardinality']}，support={item['support']}）")
    print("\n-- 自动边（全部）--")
    for item in auto:
        print(f"  {item['on']}（{item['cardinality']}，support={item['support']}，{item['note']}）")
    print("\n-- 人工规则中 support=0（依据 schema/规则，无案例证据）--")
    for item in manual:
        if int(item["support"]) == 0:
            print(f"  {item['on']}（{item['cardinality']}）")

    content = json.dumps(graph, ensure_ascii=False, indent=2) + "\n"
    old_content = output_path.read_text(encoding="utf-8") if output_path.exists() else None
    packaged_path = (
        PACKAGED_GRAPH_PATH
        if output_path.resolve() == GRAPH_PATH.resolve()
        else None
    )
    packaged_old = (
        packaged_path.read_text(encoding="utf-8")
        if packaged_path is not None and packaged_path.exists()
        else None
    )
    if meta["droppedManual"]:
        print(f"\n人工规则校验未通过 {meta['droppedManual']} 条，请核对；未写入。")
        return 1
    if not args.apply:
        sync_state = (
            "一致"
            if packaged_old == content
            else ("副本不存在" if packaged_old is None else "副本与主文件不一致，请加 --apply 同步")
        )
        if packaged_path is not None:
            print(f"\n打包副本校验：{packaged_path} → {sync_state}")
        print(f"\n[dry-run] 未写文件；目标：{output_path}（加 --apply 写入）")
        return 0
    if old_content == content and (packaged_path is None or packaged_old == content):
        print(f"\n内容无变化，保持原文件：{output_path}")
        return 0
    changed: list[str] = []
    if old_content != content:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding="utf-8")
        changed.append(str(output_path))
    if packaged_path is not None and packaged_old != content:
        packaged_path.parent.mkdir(parents=True, exist_ok=True)
        packaged_path.write_text(content, encoding="utf-8")
        changed.append(str(packaged_path))
    print(
        f"\n已写入：{'、'.join(changed)}（{len(content)} 字符，关系 {len(graph['relations'])} 条）"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
