"""M2 数据迁移：生成 epmp 知识库导入包（ds_id=2，独立于 demo 知识库）。

只生成 SQL / JSONL / 报告，**不执行任何 SQL**（后端 0003/0004 迁移完成后再由 Lead 执行）。

用法（在 server/ 目录执行）：

    uv run python -m app.tools.migrate_knowledge            # 生成全部导入产物
    uv run python -m app.tools.migrate_knowledge --dry-run  # 只打印行数与自检结果，不写文件

产物：
    seed/epmp/knowledge-import.sql        幂等导入 SQL（数据源/表/字段/代码/口径/范例）
    seed/eval-questions-epmp.jsonl        30 题评测集（EASY 10 / MEDIUM 12 / HARD 8）
    seed/epmp/org-tree-import.optional.sql 可选：组织树写入 t_code_dict(code_type='ORG')，待定
    import/epmp/M2-导入包说明.md           行数、待确认清单、执行顺序与验证 SQL
    import/epmp/knowledge-import-manifest.json 机器可读行数与自检结果

输入（M1 已验证产物，只读）：
    import/epmp/{pool-84,tables,codes,sql-candidates,org-tree}.json
    import/epmp/raw/*.json（生产库只读元数据 dump）
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):  # pragma: no cover
    pass

PROJECT_ROOT = Path(__file__).resolve().parents[3]
IMPORT_DIR = PROJECT_ROOT / "import" / "epmp"
RAW_DIR = IMPORT_DIR / "raw"
SEED_EPMP_DIR = PROJECT_ROOT / "seed" / "epmp"
SEED_DIR = PROJECT_ROOT / "seed"

DS_ID = 2
MAIN_SQL_FILE = "knowledge-import.sql"
EVAL_FILE = "eval-questions-epmp.jsonl"
ORG_OPTIONAL_FILE = "org-tree-import.optional.sql"
MANIFEST_FILE = "knowledge-import-manifest.json"
REPORT_FILE = "M2-导入包说明.md"

# 与 demo 知识库共用的术语（t_glossary 现有唯一键是 term，必须改为 (ds_id, term) 才能并存）
DEMO_GLOSSARY_TERMS = (
    "欠费", "应收电费", "实收电费", "违约金", "电费回收率", "专变用户",
    "台区线损率", "供电量", "售电量", "销户", "客户数", "欠费率",
    "欠费用户占比", "供电所归属", "账期", "环比", "平均电价",
)

# 组织：达州电力集团
ORG_DAZHOU = "5100150"


def _q(text: str | None) -> str:
    """MySQL 字符串字面量转义（反斜杠 + 单引号）。"""
    if text is None:
        return "NULL"
    return "'" + str(text).replace("\\", "\\\\").replace("'", "''") + "'"


def _v(value):
    """Python 值 → SQL 字面量。"""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    return _q(str(value))


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------
# 口径字典（从 66 条真实 SQL 反推；每条都有 definition + sql_hint）
# enabled=0 的条目在报告里列为“待甲方确认”
# ---------------------------------------------------------------------------
GLOSSARY_ENTRIES = [
    {
        "term": "应收电费",
        "synonyms": "应收金额,应收,应收电费本金",
        "definition": "按账期应向客户收取的电费本金（不含违约金），字段 m_a_rcvbl_flow.rcvbl_amt。历史/归档数据在 m_a_rcvbl_flow_arc。统计全量时必须两表合并：现表先排除已归档 id（id NOT IN 归档表），再 UNION ALL 归档表，否则会重复计数或漏掉归档账期。",
        "sql_hint": "SELECT SUM(rcvbl_amt) FROM (SELECT id,rcvbl_amt FROM m_a_rcvbl_flow WHERE id NOT IN (SELECT id FROM m_a_rcvbl_flow_arc) UNION ALL SELECT id,rcvbl_amt FROM m_a_rcvbl_flow_arc) t",
        "related_tables": "m_a_rcvbl_flow,m_a_rcvbl_flow_arc",
        "enabled": 1,
    },
    {
        "term": "实收电费",
        "synonyms": "实收金额,已收电费,实收",
        "definition": "实际收回的电费金额，字段 m_a_rcved_flow.this_rcved_amt（本次实收电费）；与应收流水通过 m_a_rcvbl_flow.id = m_a_rcved_flow.rcvbl_amt_id 关联，与收费流水通过 charge_id = m_a_pay_flow.id 关联。",
        "sql_hint": "SUM(m_a_rcved_flow.this_rcved_amt)",
        "related_tables": "m_a_rcved_flow,m_a_rcvbl_flow,m_a_pay_flow",
        "enabled": 1,
    },
    {
        "term": "欠费",
        "synonyms": "欠缴,欠电费,欠费金额,欠款",
        "definition": "客户尚未缴纳的电费金额 = 应收电费 - 实收电费（rcvbl_amt - rcved_amt），只统计大于 0 的才叫欠费。现表 m_a_rcvbl_flow 与归档表 m_a_rcvbl_flow_arc 必须合并（现表 id NOT IN 归档表，再 UNION ALL 归档表），否则欠费金额会少一截。",
        "sql_hint": "SUM(rcvbl_amt - rcved_amt) > 0；合并写法见「应收电费」",
        "related_tables": "m_a_rcvbl_flow,m_a_rcvbl_flow_arc",
        "enabled": 1,
    },
    {
        "term": "违约金",
        "synonyms": "欠违约金,滞纳金,违约",
        "definition": "逾期未缴电费产生的违约金：应收违约金 m_a_rcvbl_flow.rcvbl_penalty，已收违约金 rcved_penalty，欠违约金 = rcvbl_penalty - rcved_penalty；实收违约金在 m_a_rcved_flow.this_penalty。归档同理用 m_a_rcvbl_flow_arc。",
        "sql_hint": "SUM(rcvbl_penalty - rcved_penalty)",
        "related_tables": "m_a_rcvbl_flow,m_a_rcvbl_flow_arc,m_a_rcved_flow",
        "enabled": 1,
    },
    {
        "term": "总欠费",
        "synonyms": "欠费合计,欠费总额,合计欠费",
        "definition": "电费欠费与欠违约金之和 = (rcvbl_amt - rcved_amt) + (rcvbl_penalty - rcved_penalty)。总欠费冻结查询里现表与归档表同样要 UNION ALL 合并。",
        "sql_hint": "SUM((rcvbl_amt - rcved_amt) + (rcvbl_penalty - rcved_penalty))",
        "related_tables": "m_a_rcvbl_flow,m_a_rcvbl_flow_arc",
        "enabled": 1,
    },
    {
        "term": "现表与归档表合并",
        "synonyms": "归档表,历史数据,现表,union all,全量统计",
        "definition": "费用流水类表都有现表 + 归档表两份（m_a_rcvbl_flow / m_a_rcvbl_flow_arc、m_a_rcved_flow、m_a_pay_flow、m_a_prepay_flow 等，后缀 _arc 为归档）。只查现表会漏掉已归档账期、只查归档表会漏掉当期，全量统计必须合并：现表先 id NOT IN (SELECT id FROM 归档表) 排除已归档记录，再 UNION ALL 归档表。合并后按 cons_no/org_no/ym 汇总，避免同一 id 重复计数。",
        "sql_hint": "SELECT ... FROM m_a_rcvbl_flow WHERE id NOT IN (SELECT id FROM m_a_rcvbl_flow_arc) UNION ALL SELECT ... FROM m_a_rcvbl_flow_arc",
        "related_tables": "m_a_rcvbl_flow,m_a_rcvbl_flow_arc,m_a_rcved_flow,m_a_pay_flow,m_a_prepay_flow",
        "enabled": 1,
    },
    {
        "term": "账期",
        "synonyms": "电费年月,月份,年月,ym",
        "definition": "电费账期为 6 位字符串 yyyyMM（如 2026 年 10 月写作 '202610'）。字段：m_a_rcvbl_flow.rcvbl_ym、m_e_cons_snap_arc.ym、m_e_cons_prc_amt_arc.ym、m_r_data_arc.ym。ym 在库里是字符串，请用字符串比较（'202610'），不要写数字 202610 再依赖隐式转换。",
        "sql_hint": "ym = '202610'（近 N 个月用 ym BETWEEN '202511' AND '202610'）",
        "related_tables": "m_a_rcvbl_flow,m_e_cons_snap_arc,m_e_cons_prc_amt_arc,m_r_data_arc",
        "enabled": 1,
    },
    {
        "term": "组织单位过滤",
        "synonyms": "供电单位,单位,供电所,组织,按单位统计",
        "definition": "org_no 是组织机构 id（字符串），不是名称。按单位统计用前缀匹配 org_no LIKE '5100150%'（5100150=达州电力集团有限公司）；要包含下级单位可用 ac_org 的层级路径：id_path LIKE (SELECT CONCAT(ao.id_path,'%') FROM ac_org ao WHERE ao.id='5100118')。注意 ac_org 是组织表，不是业务编码表。",
        "sql_hint": "org_no LIKE '5100150%'；层级展开：a.id_path LIKE (SELECT CONCAT(ao.id_path,'%') FROM ac_org ao WHERE ao.id='5100118')",
        "related_tables": "ac_org",
        "enabled": 1,
    },
    {
        "term": "用电类别",
        "synonyms": "用电分类,用电性质",
        "definition": "客户用电类别，档案表 m_c_cons.elec_type_code、算费快照 m_e_cons_prc_amt_arc.elec_type_code，关联 m_p_code（code_type='elecTypeCode'）取中文名。真实值是 3 位业务码（如 905=政策性交叉补贴、445=污水处理、507=售国网；100=大工业用电、200=居民生活用电、400=工商业用电），**不是 DDL 注释里的 01/02**，一律以 t_code_dict 为准。",
        "sql_hint": "LEFT JOIN m_p_code p ON p.code_type='elecTypeCode' AND p.value=cons.elec_type_code",
        "related_tables": "m_c_cons,m_p_code,m_e_cons_prc_amt_arc",
        "enabled": 1,
    },
    {
        "term": "行业类别",
        "synonyms": "行业,行业分类,行业编码",
        "definition": "客户行业分类：档案表字段 m_c_cons.trade_code，算费快照字段 m_e_cons_snap_arc.trade_type_code（注意两处字段名不同），关联 m_p_code（code_type='tradeCode'）取中文名。",
        "sql_hint": "LEFT JOIN m_p_code p ON p.code_type='tradeCode' AND p.value=cons.trade_code",
        "related_tables": "m_c_cons,m_e_cons_snap_arc,m_p_code",
        "enabled": 1,
    },
    {
        "term": "供电电压等级",
        "synonyms": "电压等级,供电电压,电压",
        "definition": "客户供电电压等级：m_c_cons.volt_code（快照表同名字段），关联 m_p_code（code_type='psVoltCode'）。真实值是 AC00101=交流10kV、AC03802=交流380V 这类编码，不是 01/02。",
        "sql_hint": "LEFT JOIN m_p_code p ON p.code_type='psVoltCode' AND p.value=cons.volt_code",
        "related_tables": "m_c_cons,m_p_code",
        "enabled": 1,
    },
    {
        "term": "费控类型",
        "synonyms": "费控方式,费控",
        "definition": "客户费控类型：m_c_cons.ctl_mode，关联 m_p_code（code_type='ctlMode'）：01=本地费控、02=本地量控、03=无、04=中心费控。",
        "sql_hint": "LEFT JOIN m_p_code p ON p.code_type='ctlMode' AND p.value=cons.ctl_mode",
        "related_tables": "m_c_cons,m_p_code",
        "enabled": 1,
    },
    {
        "term": "用电客户状态",
        "synonyms": "用户状态,客户状态,销户",
        "definition": "客户状态 m_c_cons.status_code，关联 m_p_code（code_type='statusCode'）：0=正常用电客户、1=当前新装、2=当前变更、9=已销户。统计在册/正常客户用 status_code='0'；SQL 里也常见 <>'9'（只排除销户）的写法，两者口径不同，做“客户数”类指标时需明确。",
        "sql_hint": "status_code = '0'（在册）；status_code <> '9'（排除销户）",
        "related_tables": "m_c_cons,m_p_code",
        "enabled": 1,
    },
    {
        "term": "计量点分类",
        "synonyms": "计量点类型,计量点分类",
        "definition": "计量点分类 m_c_mp.type_code，关联 m_p_code（code_type='mpSortCode'）：01=用电客户计量点、02=关口、03=台区关口、04=变电站关口、05=电厂关口。按“用户”统计计量点/表计时通常要加 type_code='01'，排除关口和考核计量点。",
        "sql_hint": "mp.type_code = '01'",
        "related_tables": "m_c_mp,m_p_code",
        "enabled": 1,
    },
    {
        "term": "结算电量",
        "synonyms": "电量,发行电量,用电量,抄见电量",
        "definition": "结算电量字段 m_e_cons_prc_amt_arc.t_settle_pq（单位 kWh），按账期 ym + 供电单位 org_no 过滤；客户/账期维度用 m_e_cons_snap_arc（id=calc_id 关联电费主表）。不要用示数自行推算结算电量，算费口径直接取 t_settle_pq。",
        "sql_hint": "SUM(m_e_cons_prc_amt_arc.t_settle_pq)",
        "related_tables": "m_e_cons_prc_amt_arc,m_e_cons_snap_arc",
        "enabled": 1,
    },
    {
        "term": "结算电费",
        "synonyms": "电费,发行电费,应收电费总额",
        "definition": "结算电费字段 m_e_cons_prc_amt_arc.t_amt（单位元），按账期 ym + org_no 过滤。amt_type='11' 是售电侧电费记录类型（两保户/发行查询用），发电侧结算用 200/201/204 等类型，具体语义待补采 code_type 后确认。",
        "sql_hint": "SUM(m_e_cons_prc_amt_arc.t_amt)",
        "related_tables": "m_e_cons_prc_amt_arc,m_e_cons_snap_arc",
        "enabled": 1,
    },
    {
        "term": "目录电费",
        "synonyms": "目录电度电费,目录电价电费",
        "definition": "目录电度电费合计 m_e_cons_prc_amt_arc.t_cat_kwh_amt；分时明细在 m_e_kwh_amt_arc（cat_kwh_amt 目录电度电费金额、cat_kwh_prc 目录电度电价、prc_ts_code 时段：01尖峰/02峰/03平/04谷）。",
        "sql_hint": "m_e_cons_prc_amt_arc.t_cat_kwh_amt / m_e_kwh_amt_arc.cat_kwh_amt",
        "related_tables": "m_e_cons_prc_amt_arc,m_e_kwh_amt_arc",
        "enabled": 1,
    },
    {
        "term": "代征电费",
        "synonyms": "代征,基金及附加,政府性基金",
        "definition": "代征电费合计 m_e_cons_prc_amt_arc.t_pl_amt；明细在 m_e_pl_amt_arc（pl_amt 代征金额、pl_code 代征项目代码、prc_ts_code 时段），按 prc_amt_id 关联电费主表。分时损益/代征报表用 pl_code 区分基金项目。",
        "sql_hint": "SUM(m_e_cons_prc_amt_arc.t_pl_amt) / SUM(m_e_pl_amt_arc.pl_amt) GROUP BY pl_code",
        "related_tables": "m_e_cons_prc_amt_arc,m_e_pl_amt_arc",
        "enabled": 1,
    },
    {
        "term": "基本电费",
        "synonyms": "容量电费,需量电费,基本电费金额",
        "definition": "基本电费金额 m_e_base_amt_arc.ba，按 prc_amt_id 关联 m_e_cons_prc_amt_arc.id；计费方式字段 ba_calc_mode（code_type='baCalcMode'：1 按容量、2 按合同最大需量、3 按容需对比等）。",
        "sql_hint": "SUM(m_e_base_amt_arc.ba)",
        "related_tables": "m_e_base_amt_arc,m_e_cons_prc_amt_arc",
        "enabled": 1,
    },
    {
        "term": "功率因数调整电费",
        "synonyms": "力调电费,力调,功率因数调整",
        "definition": "功率因数调整电费 m_e_pf_amt_arc.pf_adj_amt（力调电费金额）、adj_factor（调整系数），按 prc_amt_id 关联电费主表 m_e_cons_prc_amt_arc。",
        "sql_hint": "SUM(m_e_pf_amt_arc.pf_adj_amt)",
        "related_tables": "m_e_pf_amt_arc,m_e_cons_prc_amt_arc",
        "enabled": 1,
    },
    {
        "term": "预收余额",
        "synonyms": "钱包余额,账户余额,预购余额",
        "definition": "客户预收（钱包）余额 m_a_acct_bal.prepay_bal；冻结金额 freeze_amt。用户余额冻结类查询用「预收余额 - 结转抵扣」近似可用余额，具体见 SQL：prepay_bal - SUM(m_a_prepay_flow.prepay_amt)（按日期过滤）。",
        "sql_hint": "m_a_acct_bal.prepay_bal；可用余额见 m_a_acct_bal.prepay_bal - m_a_prepay_flow.prepay_amt",
        "related_tables": "m_a_acct_bal,m_a_prepay_flow",
        "enabled": 1,
    },
    {
        "term": "收费金额",
        "synonyms": "实收资金,缴费金额,收费流水",
        "definition": "收费流水金额 m_a_pay_flow.rcv_amt，按收费日期 charge_date 或缴费月份 charge_ym 过滤；收费笔数 = COUNT(m_a_pay_flow.id)。对应的实收电费/违约金在 m_a_rcved_flow.this_rcved_amt / this_penalty。",
        "sql_hint": "SUM(m_a_pay_flow.rcv_amt)；COUNT(m_a_pay_flow.id)",
        "related_tables": "m_a_pay_flow,m_a_rcved_flow",
        "enabled": 1,
    },
    {
        "term": "抄表示数",
        "synonyms": "示数,抄表读数,本次示数,上次示数",
        "definition": "电能表示数 m_c_meter_read.mr_read，读数类型 read_type_code（code_type='readTypeCode'：11=有功总、12=尖、13=峰、14=谷、15=平、21=无功总…）；倍率 t_factor。抄见电量 =(本次示数-上次示数)×倍率；抄表数据归档在 m_r_data_arc（this_read/last_mr_num/t_factor/read_type_code，按 calc_id 关联快照）。",
        "sql_hint": "m_c_meter_read.mr_read、read_type_code='11'、t_factor；归档 m_r_data_arc",
        "related_tables": "m_c_meter_read,m_r_data_arc",
        "enabled": 1,
    },
    {
        "term": "台区线路",
        "synonyms": "台区,线路,供电台区",
        "definition": "客户通过计量点关联台区/线路：m_c_mp.tg_id → m_g_tg（tg_no/tg_name/pub_priv_flag 公专变标志）；m_c_mp.line_id → m_g_line（line_no/line_name）。客户与计量点用 m_c_mp.cons_id = m_c_cons.id 关联。",
        "sql_hint": "LEFT JOIN m_g_tg tg ON tg.id=mp.tg_id LEFT JOIN m_g_line ln ON ln.id=mp.line_id",
        "related_tables": "m_c_mp,m_g_tg,m_g_line",
        "enabled": 1,
    },
    {
        "term": "户号",
        "synonyms": "用户编号,客户编号,cons_no",
        "definition": "户号是客户对外标识 m_c_cons.cons_no（varchar），费用表 m_a_* 也用 cons_no 关联；m_c_cons.id 是内部 bigint 主键，客户档案子表（计量点/受电点等）用 id 关联。写 SQL 时不要混用 cons_no 与 id。",
        "sql_hint": "费用/收费表用 cons_no 关联：m_a_rcvbl_flow.cons_no = m_c_cons.cons_no；档案子表用 m_c_cons.id",
        "related_tables": "m_c_cons",
        "enabled": 1,
    },
    {
        "term": "关联户",
        "synonyms": "主户号,缴费关系,关联户查询",
        "definition": "客户缴费关系字段 m_c_cons.tmp_pay_rela_no（主户号）；一个主户号下可以有多个关联户。查询“关联户”要 tmp_pay_rela_no IS NOT NULL；查某个主户号下的户用 m_c_cons.tmp_pay_rela_no = '主户号'。",
        "sql_hint": "cons.tmp_pay_rela_no IS NOT NULL / cons.tmp_pay_rela_no = '主户号'",
        "related_tables": "m_c_cons",
        "enabled": 1,
    },
    # ---- 口径不确定，待甲方确认（enabled=0）----
    {
        "term": "欠费率",
        "synonyms": "欠费比例",
        "definition": "欠费金额占应收电费的比例（金额口径）。epmp 现有 SQL 未直接出现该指标，且是否包含违约金、是否合并归档表、是否按账期累计都未确认，暂不启用。",
        "sql_hint": "ROUND(SUM(rcvbl_amt - rcved_amt) / SUM(rcvbl_amt) * 100, 2)（待确认：是否含违约金/是否合并归档）",
        "related_tables": "m_a_rcvbl_flow,m_a_rcvbl_flow_arc",
        "enabled": 0,
    },
    {
        "term": "电费回收率",
        "synonyms": "回收率",
        "definition": "实收电费占应收电费的比例。epmp 现有 SQL 未直接出现，且“实收”是按收费流水还是按应收核销存在两种口径，需甲方确认后启用。",
        "sql_hint": "ROUND(SUM(rcved_amt) / SUM(rcvbl_amt) * 100, 2)（待确认实收口径）",
        "related_tables": "m_a_rcvbl_flow,m_a_rcvbl_flow_arc,m_a_rcved_flow",
        "enabled": 0,
    },
    {
        "term": "台区线损率",
        "synonyms": "线损率,线损",
        "definition": "台区供电量与售电量之差占供电量的比例。epmp 的线损相关表（m_e_mp_para_snap_arc / m_e_mp_pq_arc / m_e_consprc_snap_arc）在“线损去除考核表明细”里只用于取数与剔除考核表，未体现完整线损公式，需甲方确认计算口径。",
        "sql_hint": "待确认；参考 m_e_mp_para_snap_arc、m_e_mp_pq_arc、m_e_consprc_snap_arc",
        "related_tables": "m_e_mp_para_snap_arc,m_e_mp_pq_arc",
        "enabled": 0,
    },
    {
        "term": "电费类别",
        "synonyms": "amt_type,费用类型,电费类型",
        "definition": "算费主表 m_e_cons_prc_amt_arc.amt_type 的取值语义（售电侧用 '11'，发电侧用 '200'/'201'/'204'）在真实 SQL 中出现，但对应 code_type 不在本次 SQL 实际引用的 52 种里，需补采 m_p_code（疑似 calcAmtType）后再启用，避免瞎猜。",
        "sql_hint": "m_e_cons_prc_amt_arc.amt_type = '11'（语义待确认）",
        "related_tables": "m_e_cons_prc_amt_arc",
        "enabled": 0,
    },
]


# ---------------------------------------------------------------------------
# 评测集（30 题：EASY 10 / MEDIUM 12 / HARD 8）
# draft_id 不为空时表示从 M1 草案润色而来，会校验 expectTables/mustContain 与 SQL 一致
# ---------------------------------------------------------------------------
EVAL_QUESTIONS = [
    # EASY 10
    {
        "draft_id": None,
        "question": "达州电力集团下面有哪些供电单位？列出单位编号和名称",
        "expectTables": ["ac_org"],
        "expectFields": ["ac_org.id", "ac_org.name"],
        "mustContain": ["ac_org", "name"],
        "difficulty": "EASY",
        "note": "单表组织树查询；考 id 前缀过滤 '5100150%'，能跑 append 组织表",
    },
    {
        "draft_id": None,
        "question": "查一下已经销户的客户户号和户名（状态为已销户）",
        "expectTables": ["m_c_cons"],
        "expectFields": ["m_c_cons.cons_no", "m_c_cons.cons_name"],
        "mustContain": ["cons_no", "cons_name"],
        "difficulty": "EASY",
        "note": "考客户状态 status_code（销户=9）与 m_p_code statusCode 枚举使用",
    },
    {
        "draft_id": None,
        "question": "达州电力集团合同容量最大的前 20 个客户是谁？给出户号和合同容量",
        "expectTables": ["m_c_cons"],
        "expectFields": ["m_c_cons.cons_no", "m_c_cons.contract_cap"],
        "mustContain": ["contract_cap", "order by"],
        "difficulty": "EASY",
        "note": "考 Top N 才写 LIMIT（规则 3）+ 排序 + 组织前缀过滤",
    },
    {
        "draft_id": None,
        "question": "查一下用电客户类型的计量点编号和名称",
        "expectTables": ["m_c_mp"],
        "expectFields": ["m_c_mp.mp_no", "m_c_mp.mp_name"],
        "mustContain": ["mp_no", "type_code"],
        "difficulty": "EASY",
        "note": "考 mpSortCode 枚举：用电客户计量点 type_code='01'",
    },
    {
        "draft_id": None,
        "question": "查一下台区清单，给出台区编号和台区名称",
        "expectTables": ["m_g_tg"],
        "expectFields": ["m_g_tg.tg_no", "m_g_tg.tg_name"],
        "mustContain": ["tg_no", "tg_name"],
        "difficulty": "EASY",
        "note": "单表设备档案查询",
    },
    {
        "draft_id": None,
        "question": "代码字典里“用电类别”都有哪些取值？列出代码值和名称",
        "expectTables": ["m_p_code"],
        "expectFields": ["m_p_code.value", "m_p_code.name"],
        "mustContain": ["code_type", "value"],
        "difficulty": "EASY",
        "note": "考 m_p_code 代码字典查询（elecTypeCode），验证枚举中文化基础",
    },
    {
        "draft_id": None,
        "question": "达州电力集团 2026 年 10 月发行的结算电费合计是多少？",
        "expectTables": ["m_e_cons_prc_amt_arc"],
        "expectFields": ["m_e_cons_prc_amt_arc.t_amt"],
        "mustContain": ["t_amt", "ym"],
        "difficulty": "EASY",
        "note": "单表聚合 + 账期 ym='202610' + org_no 前缀",
    },
    {
        "draft_id": 7,
        "question": "查一下设置了主户号的关联户，列出户号、户名和档案票据类型",
        "expectTables": ["m_c_cons", "m_p_code"],
        "expectFields": ["m_c_cons.cons_no", "m_c_cons.tmp_pay_rela_no"],
        "mustContain": ["tmp_pay_rela_no", "note_type_code"],
        "difficulty": "EASY",
        "note": "考关联户 tmp_pay_rela_no + m_p_code noteTypeCode 关联",
    },
    {
        "draft_id": None,
        "question": "查一下户号 010225024179 的市场化类型和其他基本信息",
        "expectTables": ["m_c_cons"],
        "expectFields": ["m_c_cons.cons_no", "m_c_cons.cons_market_type"],
        "mustContain": ["cons_no", "cons_market_type"],
        "difficulty": "EASY",
        "note": "单户号精确查询；注意该系统提示词禁止 SELECT *，考察显式列出字段（市场化标识 cons_market_type）",
    },
    {
        "draft_id": None,
        "question": "查一下达州电力集团某个台区下面的计量点清单（计量点编号、名称）",
        "expectTables": ["m_c_mp", "m_g_tg"],
        "expectFields": ["m_c_mp.mp_no", "m_g_tg.tg_name"],
        "mustContain": ["mp_no", "tg_name"],
        "difficulty": "EASY",
        "note": "两表关联：m_c_mp.tg_id = m_g_tg.id",
    },
    # MEDIUM 12
    {
        "draft_id": 2,
        "question": "按管理单位统计实收电费汇总，要包括收费笔数、实收资金、本月实收和违约金",
        "expectTables": ["ac_org", "m_a_pay_flow", "m_a_rcved_flow", "m_a_acct_bal"],
        "expectFields": ["m_a_pay_flow.rcv_amt", "m_a_rcved_flow.this_rcved_amt"],
        "mustContain": ["rcv_amt", "this_rcved_amt"],
        "difficulty": "MEDIUM",
        "note": "考实收电费口径：收费流水 m_a_pay_flow 与实收 m_a_rcved_flow 的关联",
    },
    {
        "draft_id": None,
        "question": "统计永安电力 2025 年 11-12 月每个账期的户数、电费和电量",
        "expectTables": ["m_e_cons_snap_arc", "m_e_cons_prc_amt_arc", "m_e_kwh_amt_arc"],
        "expectFields": ["m_e_cons_prc_amt_arc.t_amt", "m_e_kwh_amt_arc.cat_kwh_amt"],
        "mustContain": ["t_amt", "cat_kwh_amt"],
        "difficulty": "MEDIUM",
        "note": "考算费快照 t_amt + 分时明细反推电量（cat_kwh_amt/cat_kwh_prc，NULLIF 防除零）",
    },
    {
        "draft_id": 6,
        "question": "查一下某个主户号下关联户 2025 年逐月的电量和电费",
        "expectTables": ["m_c_cons", "ac_org", "m_e_cons_snap_arc", "m_e_cons_prc_amt_arc", "m_p_code"],
        "expectFields": ["m_e_cons_prc_amt_arc.t_amt", "m_e_cons_prc_amt_arc.t_settle_pq"],
        "mustContain": ["tmp_pay_rela_no", "t_settle_pq"],
        "difficulty": "MEDIUM",
        "note": "考关联户 + 逐月 CASE WHEN 汇总 + 枚举中文化（statusCode/elecTypeCode/psVoltCode）",
    },
    {
        "draft_id": 12,
        "question": "按行业类别统计达州电力集团 2023 年 12 月的电量和电费",
        "expectTables": ["m_e_cons_snap_arc", "m_e_cons_prc_amt_arc", "ac_org", "m_p_code"],
        "expectFields": ["m_e_cons_snap_arc.trade_type_code", "m_e_cons_prc_amt_arc.t_amt"],
        "mustContain": ["tradeCode", "group by"],
        "difficulty": "MEDIUM",
        "note": "考行业字段名差异：快照表是 trade_type_code，档案表是 trade_code",
    },
    {
        "draft_id": 14,
        "question": "查永安电力客户的城农网标志和票据类型，列出供电单位、户号、户名",
        "expectTables": ["m_c_cons", "ac_org", "m_p_code"],
        "expectFields": ["m_c_cons.rural_cons_code", "m_c_cons.note_type_code"],
        "mustContain": ["rural_cons_code", "note_type_code"],
        "difficulty": "MEDIUM",
        "note": "考两个枚举：ruralConsCode、noteTypeCode（注意 SQL 里 code_type 大小写不一致）",
    },
    {
        "draft_id": 19,
        "question": "查一下某户号当前的电费欠费、欠违约金、钱包余额和总欠费",
        "expectTables": ["m_c_cons", "ac_org", "m_a_rcvbl_flow", "m_a_acct_bal"],
        "expectFields": ["m_a_rcvbl_flow.rcvbl_amt", "m_a_acct_bal.prepay_bal"],
        "mustContain": ["rcvbl_amt", "prepay_bal"],
        "difficulty": "MEDIUM",
        "note": "考欠费 = rcvbl_amt - rcved_amt，以及总欠费含违约金",
    },
    {
        "draft_id": 20,
        "question": "对比用户 2025 年 2-7 月的快照算费电价是否发生变化",
        "expectTables": ["m_e_cons_snap_arc", "m_e_cons_prc_amt_arc", "m_e_cat_prc", "ac_org"],
        "expectFields": ["m_e_cons_prc_amt_arc.prc_code", "m_e_cat_prc.cat_prc_name"],
        "mustContain": ["prc_code", "para_vn"],
        "difficulty": "MEDIUM",
        "note": "考快照电价一致性：按 ym 逐月取 prc_code 比较，para_vn 关联目录电价",
    },
    {
        "draft_id": 26,
        "question": "查合江电力 2025 年 2-7 月抄表电量连续为 0 的用户",
        "expectTables": ["m_c_cons", "ac_org", "m_p_code", "m_e_cons_snap_arc", "m_e_cons_prc_amt_arc"],
        "expectFields": ["m_e_cons_prc_amt_arc.t_settle_pq"],
        "mustContain": ["t_settle_pq", "status_code"],
        "difficulty": "MEDIUM",
        "note": "考多月区间聚合 + 电量为 0 的过滤 + 排除销户",
    },
    {
        "draft_id": 28,
        "question": "按县公司统计 2025 年 7 月发行的电量和电费",
        "expectTables": ["m_e_cons_snap_arc", "m_e_cons_prc_amt_arc", "ac_org"],
        "expectFields": ["m_e_cons_prc_amt_arc.t_amt", "m_e_cons_prc_amt_arc.t_settle_pq"],
        "mustContain": ["org_no", "t_settle_pq"],
        "difficulty": "MEDIUM",
        "note": "考县公司归属：按 org_no 前 7 位关联 ac_org",
    },
    {
        "draft_id": 31,
        "question": "查一段时间的收费金额、预收金额，以及它们抵扣的电费账期",
        "expectTables": ["m_c_cons", "m_a_pay_flow", "m_a_prepay_flow", "m_a_rcved_flow", "ac_org"],
        "expectFields": ["m_a_pay_flow.rcv_amt", "m_a_prepay_flow.prepay_amt"],
        "mustContain": ["charge_date", "prepay_amt"],
        "difficulty": "MEDIUM",
        "note": "考收费/预收/实收三张流水的关系：charge_id 关联",
    },
    {
        "draft_id": 40,
        "question": "查用户的变压器信息和启用停用时间（含单位编码、用户编号、变压器容量）",
        "expectTables": ["m_c_cons", "ac_org", "m_c_sp", "m_g_tran"],
        "expectFields": ["m_g_tran.plate_cap", "m_g_tran.actual_start_date"],
        "mustContain": ["actual_start_date", "plate_cap"],
        "difficulty": "MEDIUM",
        "note": "考变压器档案 m_g_tran 与客户关联，及运行状态枚举",
    },
    {
        "draft_id": 43,
        "question": "查一下计量点级别为空的用户和计量点（供电所、户号、计量点编号）",
        "expectTables": ["m_c_cons", "ac_org", "m_c_sp", "m_c_mp"],
        "expectFields": ["m_c_mp.mp_level", "m_c_mp.mp_no"],
        "mustContain": ["mp_level", "is null"],
        "difficulty": "MEDIUM",
        "note": "考条件过滤 mp_level IS NULL + 计量点分类 type_code='01'",
    },
    # HARD 8
    {
        "draft_id": 48,
        "question": "达州电力集团近一年（2025-11 至 2026-10）的欠费客户清单：要户号、户名、用电类别、欠费金额和近两年违约次数",
        "expectTables": ["m_c_cons", "ac_org", "m_a_rcvbl_flow", "m_a_rcvbl_flow_arc"],
        "expectFields": ["m_a_rcvbl_flow.rcvbl_amt", "m_a_rcvbl_flow_arc.rcvbl_amt"],
        "mustContain": ["union all", "rcvbl_amt"],
        "difficulty": "HARD",
        "note": "★核心口径：欠费金额 = rcvbl_amt-rcved_amt，现表与归档表必须 UNION ALL 合并（现表 NOT IN 归档），否则少一截",
    },
    {
        "draft_id": 3,
        "question": "查一下各关口计量点的信息：计量点编号、名称、所属线路台区、电能表出厂编号、倍率和最后抄表日期",
        "expectTables": ["m_c_mp", "m_c_meter", "m_c_meter_read", "m_g_tg", "m_g_line"],
        "expectFields": ["m_c_mp.mp_no", "m_c_meter.t_factor"],
        "mustContain": ["type_code", "read_type_code"],
        "difficulty": "HARD",
        "note": "考关口表：计量点 type_code（02）与示数 read_type_code、台区线路多表关联",
    },
    {
        "draft_id": 22,
        "question": "查永安电力某时间段的收费明细：户号、户名、台区、抄表段、收费员、收费金额、实收电费和违约金",
        "expectTables": ["m_a_pay_flow", "m_a_rcved_flow", "m_c_cons", "m_g_tg", "m_r_sect", "ac_org"],
        "expectFields": ["m_a_pay_flow.rcv_amt", "m_a_rcved_flow.this_rcved_amt"],
        "mustContain": ["charge_date", "this_penalty"],
        "difficulty": "HARD",
        "note": "考收费流水 12 表关联、收费方式/结算方式枚举与日期范围",
    },
    {
        "draft_id": 25,
        "question": "导出日常档案：单位、抄表段、用户、状态、费控类型、用电分类、电价码、电能表倍率等",
        "expectTables": ["m_c_cons", "ac_org", "m_c_sp", "m_c_mp", "m_c_meter", "m_r_sect"],
        "expectFields": ["m_c_cons.cons_no", "m_c_meter.t_factor"],
        "mustContain": ["t_factor", "cons_no"],
        "difficulty": "HARD",
        "note": "多表大宽表：档案主链 cons→sp→mp→meter→sect，枚举全部中文化",
    },
    {
        "draft_id": 34,
        "question": "查欠费冻结用户明细：户号、户名、应收实收、欠费金额、抄表段、线路、台区、联系方式",
        "expectTables": ["m_a_rcvbl_flow_arc", "m_c_cons", "m_r_sect", "m_g_line", "m_g_tg"],
        "expectFields": ["m_a_rcvbl_flow_arc.rcvbl_amt", "m_a_rcvbl_flow_arc.rcvbl_penalty"],
        "mustContain": ["union all", "rcvbl_amt"],
        "difficulty": "HARD",
        "note": "欠费冻结：归档表为主 + UNION ALL 现表 + 抄表段/线路/台区多表",
    },
    {
        "draft_id": 37,
        "question": "按供电所统计用户钱包余额：预收余额减去已收未冲抵的预收金额",
        "expectTables": ["m_c_cons", "ac_org", "m_a_acct_bal", "m_a_prepay_flow", "m_r_sect", "m_g_tg"],
        "expectFields": ["m_a_acct_bal.prepay_bal", "m_a_prepay_flow.prepay_amt"],
        "mustContain": ["prepay_bal", "prepay_date"],
        "difficulty": "HARD",
        "note": "考预收余额口径 + 时间过滤 + 抄表段/线路/台区归属",
    },
    {
        "draft_id": 42,
        "question": "查开江电力 2025 年 10 月去除考核表后的线损明细用户电量",
        "expectTables": ["m_e_mp_para_snap_arc", "m_e_mp_pq_arc", "m_c_mp", "m_c_cons", "ac_org"],
        "expectFields": ["m_e_mp_pq_arc.settle_apq", "m_c_mp.mp_no"],
        "mustContain": ["settle_apq", "exists"],
        "difficulty": "HARD",
        "note": "考计量点电量快照 + 考核表剔除（EXISTS 子查询），线损口径候选",
    },
    {
        "draft_id": 9,
        "question": "查永安电力分布式光伏/发电共用用户的档案信息：发电用户名称、并网日期、发电方式、上网关口计量点",
        "expectTables": ["m_c_fc_gc", "ac_org", "m_c_cons", "m_c_mp", "m_c_meter"],
        "expectFields": ["m_c_fc_gc.gc_no", "m_c_fc_gc.gc_name"],
        "mustContain": ["gc_no", "code_type"],
        "difficulty": "HARD",
        "note": "考发电档案多表关联 + 发电相关枚举（gcStatusCode/gcTypeCode/absoMode 等）",
    },
]


# 范例库 question 人工改写（key=sql-candidates 单元 id）
EXAMPLE_QUESTION_OVERRIDES = {
    2: "按管理单位汇总实收电费：收费笔数、实收资金、结转抵扣、本月实收、违约金和期初期末结余",
    6: "查各关口计量点的编号、名称、所属线路台区、电能表出厂编号倍率和最后抄表日期",
    8: "查指定时间段的缴费记录：缴费月份、收费金额、预收金额、实收电费和违约金",
    9: "按年份统计两保户客户的电费与电量",
    10: "查主户号下关联户 2025 年 1-12 月逐月的电量和电费",
    12: "查设置了主户号的关联户，以及他们的档案票据类型",
    13: "查达州电力集团内设置了主户号的关联户清单",
    18: "按行业类别统计达州电力集团 2023 年 12 月的结算电量和电费",
    20: "查达州电力集团客户的城农网标志和票据类型",
    26: "查指定户号的当前钱包余额、电费欠费、欠违约金和总欠费",
    28: "对比用户 2-7 月快照算费电价是否一致",
    29: "查总欠费大于 0 的用户冻结清单（含县公司、供电所、应收实收和欠费）",
    36: "查合江电力 2025 年 2-7 月抄表电量连续为 0 的用户",
    37: "查永安电力 2025 年 8 月发行的电量和电费",
    38: "按县公司统计 2025 年 7 月发行的电量和电费",
    41: "查用户最近 6 个月的快照算费电价",
    42: "判断用户最近 6 个月的算费电价是否一致",
    43: "查一段时间的收费金额、预收金额以及抵扣的电费账期",
    51: "按供电所统计用户钱包余额（预收余额减已收未冲抵金额）",
    52: "查达州电力集团用户的钱包余额（含抄表段、线路、台区）",
    54: "查大工业用户 2026 年 1 月的结算电量和电费（按电价编码汇总）",
    69: "按用电类别统计达州电力集团 2026 年 10 月的电量和电费",
    70: "按行业类别统计达州电力集团 2023 年 12 月的电量和电费",
}


# ---------------------------------------------------------------------------
# 数据装配
# ---------------------------------------------------------------------------
def load_inputs(base_dir: Path = IMPORT_DIR) -> dict:
    """加载 M1 产物与生产库 dump（DDL 也重新解析一次，用于识别生成列）。"""
    from app.tools import migrate_epmp as m1

    data = {
        "pool": _read_json(base_dir / "pool-84.json"),
        "tables": _read_json(base_dir / "tables.json"),
        "codes": _read_json(base_dir / "codes.json"),
        "sql": _read_json(base_dir / "sql-candidates.json"),
        "org": _read_json(base_dir / "org-tree.json"),
        "drafts": [
            json.loads(line)
            for line in (base_dir / "eval-questions-draft.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ],
        "raw_tables": _read_json(base_dir / "raw" / "epmp_tables.json"),
        "raw_columns": _read_json(base_dir / "raw" / "epmp_columns.json"),
        "raw_keys": _read_json(base_dir / "raw" / "epmp_keys.json"),
        "raw_codes": _read_json(base_dir / "raw" / "m_p_code.json"),
        "raw_org": _read_json(base_dir / "raw" / "ac_org.json"),
        "ddl_tables": m1.parse_ddl(m1._read_text(m1.DDL_FILE)),
    }
    return data


def _decode_comment(raw: str | None) -> str:
    """复用 M1 的注释解码规则（去 \\r\\n 字面量、压缩空白）。"""
    if not raw:
        return ""
    s = raw.replace("''", "'")
    s = s.replace("\\r\\n", " ").replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    s = s.replace("\\'", "'").replace('\\"', '"').replace("\\\\", "\\")
    return re.sub(r"\s+", " ", s).strip()


def _truncate(text: str | None, limit: int) -> str | None:
    if text is None:
        return None
    text = text.strip()
    return text if len(text) <= limit else text[:limit]


def short_name_from_comment(comment: str | None) -> str | None:
    """注释首句 → 中文名（按 : ： 1) 切分，去 \\r\\n，截 40 字）。"""
    decoded = _decode_comment(comment)
    if not decoded:
        return None
    if re.match(r"^[1１][)）]", decoded):
        return None
    m = re.match(r"^(.{1,40}?)\s*[:：]", decoded)
    if m and m.group(1).strip():
        return _truncate(m.group(1).strip(), 40)
    return _truncate(decoded, 40)


def _db_column_maps(raw_columns: list[dict]) -> dict[str, list[dict]]:
    result: dict[str, list[dict]] = {}
    for col in raw_columns:
        result.setdefault(col["table_name"], []).append(col)
    for cols in result.values():
        cols.sort(key=lambda c: int(c.get("ordinal_position") or 0))
    return result


def build_table_rows(pool: dict, tables_payload: dict, raw_tables: list[dict]) -> list[dict]:
    """84 张表 → t_table_dict 行。"""
    ddl_map = {t["tableName"]: t for t in tables_payload["tables"]}
    raw_map = {t["table_name"]: t for t in raw_tables}
    rows: list[dict] = []
    for item in pool["tables"]:
        name = item["tableName"]
        ddl = ddl_map.get(name)
        db_comment = (raw_map.get(name) or {}).get("table_comment")
        # table_comment：DDL 详细说明优先，其次生产库注释；去 \r\n、压缩、截 512
        long_comment = _decode_comment(ddl["remark"] if ddl and ddl.get("remark") else db_comment)
        business_name = item.get("tableCn") or short_name_from_comment(db_comment)
        if not business_name and ddl and ddl.get("tableCn"):
            business_name = ddl["tableCn"]
        rows.append(
            {
                "table_name": name,
                "table_comment": _truncate(long_comment, 512),
                "business_name": _truncate(business_name, 255),
                "column_count": item["columnCount"],
                "is_common": 0,
                "pool_status": 1,
                "source": item["source"],
            }
        )
    # 同名/同注释的现表与归档表要区分开，否则模型分不清
    by_business: dict[str, list[str]] = {}
    for row in rows:
        if row["business_name"]:
            by_business.setdefault(row["business_name"], []).append(row["table_name"])
    for business, names in by_business.items():
        if len(names) < 2:
            continue
        for name in names:
            row = next(r for r in rows if r["table_name"] == name)
            if name.endswith("_arc"):
                row["business_name"] = f"{business}（归档）"
            elif f"{name}_arc" in names:
                row["business_name"] = f"{business}（现表）"
    return rows


def _code_type_column_map(sql_payload: dict) -> dict[str, set[str]]:
    """从真实 SQL 的 `code_type='X' and value=alias.column` 反推 字段名 → code_type 集合。"""
    mapping: dict[str, set[str]] = {}
    pattern = re.compile(
        r"code_type\s*=\s*'([^']+)'\s*(?:and|AND)\s*[\w`]+\.`?value`?\s*=\s*[\w`]+\.`?(\w+)`?"
    )
    for unit in sql_payload["units"]:
        for stmt in unit["statements"]:
            if not stmt.get("usable"):
                continue
            for match in pattern.finditer(stmt["sql"]):
                mapping.setdefault(match.group(2).lower(), set()).add(match.group(1))
    return mapping


def _generated_columns(ddl_tables: list) -> set[tuple[str, str]]:
    generated = set()
    for table in ddl_tables:
        for col in table.columns:
            if "GENERATED" in (col.definition or "").upper():
                generated.add((table.table_name, col.name))
    return generated


def build_column_rows(
    pool: dict,
    tables_payload: dict,
    raw_columns: list[dict],
    sql_payload: dict,
    codes_payload: dict,
    ddl_tables: list | None = None,
) -> list[dict]:
    """84 张表全部字段 → t_column_dict 行（数据/类型/注释以生产库 dump 为准）。"""
    from app.tools import migrate_epmp as m1

    column_map = _db_column_maps(raw_columns)
    pool_names = [t["tableName"] for t in pool["tables"]]
    code_type_by_column = _code_type_column_map(sql_payload)
    code_types_lower = {c["codeType"].lower() for c in codes_payload["codes"]}
    generated = _generated_columns(ddl_tables or [])
    deprecated_pattern = re.compile(r"已废弃|已被.{0,20}(代替|取代|替代)|暂时不删除|暂不删除|不再使用")

    def camel(name: str, suffix: str) -> str:
        """elec_type_code → elecTypeCode（用于没有 SQL join 映射时的枚举兜底识别）。"""
        parts = name.split("_")
        return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])

    rows: list[dict] = []
    for table_name in pool_names:
        for col in column_map.get(table_name, []):
            column_name = col["column_name"]
            comment = _decode_comment(col.get("column_comment"))
            business_name = m1.derive_column_cn(comment) if comment else None
            lowered = column_name.lower()
            is_enum = 0
            if lowered.endswith(("_code", "_flag", "_mode", "_status", "_type")):
                candidates = {t.lower() for t in code_type_by_column.get(lowered, set())}
                for suffix in ("_code", "_flag", "_mode", "_status", "_type"):
                    if lowered.endswith(suffix):
                        candidates.add(camel(lowered, suffix).lower())
                        break
                if candidates & code_types_lower or code_type_by_column.get(lowered):
                    is_enum = 1
            rows.append(
                {
                    "table_name": table_name,
                    "column_name": column_name,
                    "data_type": col.get("column_type"),
                    "column_comment": _truncate(comment, 512) or None,
                    "business_name": business_name,
                    "ai_suggest": None,
                    "review_status": 1 if comment else 0,
                    "is_enum": is_enum,
                    "source": "SYNC",
                    "is_generated": 1 if (table_name, column_name) in generated else 0,
                    "is_deprecated": 1 if deprecated_pattern.search(comment) else 0,
                }
            )
    return rows


def build_code_rows(codes_payload: dict, raw_codes: list[dict]) -> list[dict]:
    """52 种 code_type / 2243 条 → t_code_dict 行（补 parent_value 多级代码）。"""
    id_to_value = {c["id"]: c.get("value") for c in raw_codes if c.get("id")}
    parent_by_key: dict[tuple[str, str], str | None] = {}
    for code in raw_codes:
        if code.get("take_effect_flag") != 1 or not code.get("code_type"):
            continue
        parent_id = code.get("p_code")
        parent_value = id_to_value.get(parent_id) if parent_id else None
        parent_by_key.setdefault((code["code_type"], str(code.get("value"))), parent_value)
    rows = []
    for code in codes_payload["codes"]:
        key = (code["codeType"], str(code["value"]))
        rows.append(
            {
                "code_type": code["codeType"],
                "code_value": str(code["value"]),
                "code_name": code["name"],
                "parent_value": parent_by_key.get(key),
                "source": "SYNC",
                "review_status": 1,
            }
        )
    return rows


def _find_statement_sql(sql_payload: dict, unit_id: int, statement_index: int) -> str | None:
    for unit in sql_payload["units"]:
        if unit["id"] != unit_id:
            continue
        for stmt in unit["statements"]:
            if stmt["index"] == statement_index:
                return stmt["sql"]
    return None


def _org_name(org_id: str, raw_org: list[dict]) -> str | None:
    for org in raw_org:
        if org.get("id") == org_id:
            name = (org.get("short_name") or "").strip() or (org.get("name") or "").strip()
            return name or None
    return None


def _period_from_sql(sql: str) -> str | None:
    m = re.search(r"\bym\s*=\s*'?((?:19|20)\d{4})'?", sql)
    if m:
        v = m.group(1)
        return f"{v[:4]}年{int(v[4:])}月"
    m = re.search(r"\bym\s+between\s+'?((?:19|20)\d{4})'?\s+and\s+'?((?:19|20)\d{4})'?", sql, re.I)
    if m:
        return f"{m.group(1)[:4]}年{int(m.group(1)[4:])}月至{m.group(2)[:4]}年{int(m.group(2)[4:])}月"
    return None


def _metrics(sql: str) -> list[str]:
    names = re.findall(r"(?i)\bas\s+[`'\"]?([\u4e00-\u9fff][^`'\",]{1,14})[`'\"]?", sql)
    result = []
    for name in names:
        name = name.strip()
        if name and name not in result:
            result.append(name)
    return result[:4]


def humanize_question(unit: dict, sql: str, raw_org: list[dict]) -> str:
    """把文件/分段名 + SQL 里的机构/账期/指标，改写成运维口吻的问题。"""
    if unit["id"] in EXAMPLE_QUESTION_OVERRIDES:
        return EXAMPLE_QUESTION_OVERRIDES[unit["id"]]
    section = unit.get("section") or unit.get("question") or f"单元{unit['id']}"
    stem = re.sub(r"(?i)\.sql$", "", section).strip()
    stem = stem.replace("_新", "")
    subject = stem[:-2] if stem.endswith("查询") else stem
    prefix = ""
    org_id = re.search(r"(?i)like\s*'?(5100\d{3})%'", sql)
    if org_id:
        org_name = _org_name(org_id.group(1), raw_org)
        if org_name:
            prefix += org_name
    period = _period_from_sql(sql)
    if period:
        prefix += period
    if re.match(r"^(导出|分时损益导出)|报表$", stem):
        core = subject
    elif re.match(r"^查", subject):
        core = subject
    else:
        core = f"查一下{prefix}{subject}" if prefix else f"查一下{subject}"
    metrics = _metrics(sql)
    if metrics:
        core += "（含" + "、".join(metrics[:3]) + "）"
    return core


def build_example_rows(sql_payload: dict, raw_org: list[dict]) -> list[dict]:
    """usableStrict=true 且 reconstructed=false 的语句 → t_sql_example（每个单元取 1 条）。"""
    rows: list[dict] = []
    for unit in sql_payload["units"]:
        if unit["domain"] == "其他":
            continue
        candidate = None
        for stmt in unit["statements"]:
            if stmt.get("usableStrict") and stmt.get("usable"):
                if candidate is None or len(stmt["tablesUsed"]) > len(candidate["tablesUsed"]):
                    candidate = stmt
        if candidate is None:
            continue
        sql = candidate["sql"].strip()
        if re.search(r"(?i)\bselect\s+\*", sql):
            continue  # 范例库不教 SELECT *
        rows.append(
            {
                "question": humanize_question(unit, sql, raw_org),
                "sql_text": sql,
                "tables_used": ",".join(t.split(".")[-1] for t in candidate["tablesUsed"])[:512],
                "domain": unit["domain"],
                "source": "IMPORT",
                "verified": 0,
                "enabled": 1,
                "usage_count": 0,
                "created_by": "migrate_knowledge",
            }
        )
    return rows


def build_eval_questions(sql_payload: dict, drafts: list[dict], pool_names: set[str]) -> tuple[list[dict], list[str]]:
    """把 M1 的 50 题草案润色成 30 题，并校验与对应 SQL 的一致性。"""
    draft_map = {d["id"]: d for d in drafts}
    errors: list[str] = []
    questions: list[dict] = []
    for idx, spec in enumerate(EVAL_QUESTIONS, start=1):
        draft = draft_map.get(spec["draft_id"]) if spec.get("draft_id") else None
        if spec.get("draft_id") and draft is None:
            errors.append(f"评测题 {idx}: draft_id={spec['draft_id']} 不在草案里")
        if draft:
            draft_tables = set(draft["expectTables"])
            if not set(spec["expectTables"]) <= draft_tables:
                errors.append(f"评测题 {idx}: expectTables 不是草案表集合的子集 {spec['expectTables']} vs {sorted(draft_tables)}")
            sql = _find_statement_sql(
                sql_payload, draft["source"]["unitId"], draft["source"]["statementIndex"]
            )
            if not sql:
                errors.append(f"评测题 {idx}: 找不到草案对应的 SQL")
            else:
                lowered = sql.lower()
                for fragment in spec["mustContain"]:
                    if not re.search(r"\b" + re.escape(fragment.lower()) + r"\b", lowered):
                        errors.append(f"评测题 {idx}: mustContain `{fragment}` 未出现在对应 SQL 中")
        for table in spec["expectTables"]:
            if table.lower() not in pool_names:
                errors.append(f"评测题 {idx}: 表 {table} 不在 84 张表池内")
        questions.append(
            {
                "id": idx,
                "question": spec["question"],
                "expectTables": spec["expectTables"],
                "expectFields": spec["expectFields"],
                "mustContain": spec["mustContain"],
                "difficulty": spec["difficulty"],
                "note": spec["note"],
            }
        )
    counts = {level: sum(1 for q in questions if q["difficulty"] == level) for level in ("EASY", "MEDIUM", "HARD")}
    if counts != {"EASY": 10, "MEDIUM": 12, "HARD": 8}:
        errors.append(f"评测题难度分布不对：{counts}")
    if len(questions) != 30:
        errors.append(f"评测题数量不是 30：{len(questions)}")
    return questions, errors


# ---------------------------------------------------------------------------
# SQL 语句构造
# ---------------------------------------------------------------------------
def _insert_batches(
    table: str,
    columns: list[str],
    rows: list[dict],
    on_duplicate: list[str] | None = None,
    chunk_size: int = 200,
) -> list[str]:
    """生成批量 INSERT（可选 ON DUPLICATE KEY UPDATE），单条语句最多 chunk_size 行。"""
    statements: list[str] = []
    header = f"INSERT INTO `{table}` ({', '.join('`' + c + '`' for c in columns)}) VALUES"
    suffix = ";"
    if on_duplicate:
        suffix = "\nON DUPLICATE KEY UPDATE " + ", ".join(f"`{c}` = VALUES(`{c}`)" for c in on_duplicate) + ";"
    for offset in range(0, len(rows), chunk_size):
        batch = rows[offset : offset + chunk_size]
        values = ",\n".join(
            "(" + ", ".join(_v(row.get(c)) for c in columns) + ")" for row in batch
        )
        statements.append(f"{header}\n{values}{suffix}")
    return statements


def build_sql(
    table_rows: list[dict],
    column_rows: list[dict],
    code_rows: list[dict],
    example_rows: list[dict],
    glossary_rows: list[dict],
    expected_counts: dict,
) -> str:
    """组装 seed/epmp/knowledge-import.sql（幂等：upsert / ds_id=2 先删后插）。"""
    out: list[str] = []
    out.append("-- =============================================================")
    out.append("-- epmp 知识库导入包（ds_id=2，独立知识库；不覆盖 ds_id=1 的 demo 数据）")
    out.append("-- 由 server/app/tools/migrate_knowledge.py 自动生成，请勿手工修改")
    out.append(f"-- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    out.append("--")
    out.append("-- 【执行前置条件】")
    out.append("--   1) 已执行 alembic 0003_multi_kb（t_code_dict、pool_status/source/is_generated/is_deprecated、ds_id 列）")
    out.append("--   2) 已执行 0004_glossary_scope：t_glossary.ds_id 为 NOT NULL DEFAULT 0（0=全局），")
    out.append("--      唯一键改为 (term, ds_id)，现有 17 条 demo 口径已归到 ds_id=1。")
    out.append("--      本文件口径全部显式写 ds_id=2，术语用自然名（欠费/应收电费…），与 demo 同名可并存。")
    out.append("--   3) t_table_dict.pool_status 显式写 1（后端字段默认 0，不写会导致 84 张表不进 prompt）")
    out.append("--")
    out.append("-- 【安全边界】本文件只写 ds_id=2 的数据；所有 DELETE 都带 ds_id = 2 条件，不触碰 ds_id=1")
    out.append("-- =============================================================")
    out.append("SET NAMES utf8mb4;")
    out.append("")
    out.append("START TRANSACTION;")
    out.append("")

    # §1 数据源
    out.append("-- -------------------------------------------------------------")
    out.append("-- 1. 数据源：id=2 营销库(epmp) → 本地 epmp_mock 结构库（84 张表，无数据）")
    out.append("--    注意：password_enc 为明文占位（M3 的 Fernet 加密在运行时处理，执行后请确认接口能解密）")
    out.append("-- -------------------------------------------------------------")
    out.extend(
        _insert_batches(
            "t_datasource",
            [
                "id", "name", "db_type", "jdbc_url", "username", "password_enc", "db_schema",
                "read_only_checked", "is_default", "display_name", "sort_no", "enabled",
            ],
            [
                {
                    "id": DS_ID,
                    "name": "epmp",
                    "db_type": "mysql",
                    "jdbc_url": "mysql+pymysql://epmp_ro:epmp_ro_2026@127.0.0.1:3306/epmp_mock?charset=utf8mb4",
                    "username": "epmp_ro",
                    "password_enc": "epmp_ro_2026",
                    "db_schema": "epmp_mock",
                    "read_only_checked": 1,
                    "is_default": 0,
                    "display_name": "营销库(epmp)",
                    "sort_no": 2,
                    "enabled": 1,
                }
            ],
            on_duplicate=[
                "name", "db_type", "jdbc_url", "username", "password_enc", "db_schema",
                "read_only_checked", "is_default", "display_name", "sort_no", "enabled",
            ],
        )
    )
    out.append("")

    # §2 表字典
    out.append("-- -------------------------------------------------------------")
    out.append(f"-- 2. 表字典：{len(table_rows)} 张表池表，pool_status=1（核心表，注入 prompt）")
    out.append("-- -------------------------------------------------------------")
    out.extend(
        _insert_batches(
            "t_table_dict",
            ["ds_id", "table_name", "table_comment", "business_name", "column_count", "is_common", "pool_status", "source"],
            [dict(row, ds_id=DS_ID) for row in table_rows],
            on_duplicate=["table_comment", "business_name", "column_count", "is_common", "pool_status", "source"],
            chunk_size=50,
        )
    )
    out.append("")

    # §3 字段字典
    out.append("-- -------------------------------------------------------------")
    out.append(f"-- 3. 字段字典：{len(column_rows)} 行；有注释→review_status=1；生成列/废弃列已标记")
    out.append("-- -------------------------------------------------------------")
    out.extend(
        _insert_batches(
            "t_column_dict",
            [
                "ds_id", "table_name", "column_name", "data_type", "column_comment", "business_name",
                "ai_suggest", "review_status", "is_enum", "source", "is_generated", "is_deprecated",
            ],
            [dict(row, ds_id=DS_ID) for row in column_rows],
            on_duplicate=[
                "data_type", "column_comment", "business_name", "ai_suggest", "review_status",
                "is_enum", "source", "is_generated", "is_deprecated",
            ],
            chunk_size=150,
        )
    )
    out.append("")

    # §4 代码字典
    out.append("-- -------------------------------------------------------------")
    out.append(f"-- 4. 代码字典：{len(code_rows)} 条 / {len({r['code_type'] for r in code_rows})} 种 code_type（来自 m_p_code，take_effect_flag=1）")
    out.append("--    ⚠️ elecTypeCode 实际是 905/445/507 三位码，DDL 注释里的 01/02 已过时，以本表为准")
    out.append("-- -------------------------------------------------------------")
    out.extend(
        _insert_batches(
            "t_code_dict",
            ["ds_id", "code_type", "code_value", "code_name", "parent_value", "source", "review_status"],
            [dict(row, ds_id=DS_ID) for row in code_rows],
            on_duplicate=["code_name", "parent_value", "source", "review_status"],
            chunk_size=200,
        )
    )
    out.append("")

    # §5 口径字典
    out.append("-- -------------------------------------------------------------")
    enabled_count = sum(1 for g in glossary_rows if g["enabled"])
    out.append(f"-- 5. 口径字典：{len(glossary_rows)} 条（enabled=1 的 {enabled_count} 条；enabled=0 待甲方确认）")
    out.append("--    幂等：先删 ds_id=2 的旧口径，再插入；不触碰 ds_id=1 / 全局口径")
    out.append("-- -------------------------------------------------------------")
    out.append(f"DELETE FROM `t_glossary` WHERE `ds_id` = {DS_ID};")
    out.extend(
        _insert_batches(
            "t_glossary",
            ["ds_id", "term", "synonyms", "definition", "sql_hint", "related_tables", "enabled"],
            [dict(row, ds_id=DS_ID) for row in glossary_rows],
            chunk_size=50,
        )
    )
    out.append("")

    # §6 范例库
    out.append("-- -------------------------------------------------------------")
    out.append(f"-- 6. 范例库：{len(example_rows)} 条（usableStrict=true 且 reconstructed=false；verified=0 未在真实库跑过）")
    out.append("--    幂等：先删 ds_id=2 的旧范例，再插入；不触碰 ds_id=1")
    out.append("-- -------------------------------------------------------------")
    out.append(f"DELETE FROM `t_sql_example` WHERE `ds_id` = {DS_ID};")
    out.extend(
        _insert_batches(
            "t_sql_example",
            ["ds_id", "question", "sql_text", "tables_used", "domain", "source", "verified", "enabled", "usage_count", "created_by"],
            [dict(row, ds_id=DS_ID) for row in example_rows],
            chunk_size=30,
        )
    )
    out.append("")

    out.append("COMMIT;")
    out.append("")
    out.append("-- =============================================================")
    out.append("-- 执行后验证（Lead 用）：")
    out.append("--   SELECT COUNT(*) FROM t_table_dict    WHERE ds_id=2;  -- 期望 84")
    out.append(f"--   SELECT COUNT(*) FROM t_column_dict   WHERE ds_id=2;  -- 期望 {expected_counts['columns']}")
    out.append(f"--   SELECT COUNT(*) FROM t_code_dict     WHERE ds_id=2;  -- 期望 {expected_counts['codes']}")
    out.append(f"--   SELECT COUNT(*) FROM t_glossary      WHERE ds_id=2;  -- 期望 {expected_counts['glossary']}")
    out.append(f"--   SELECT COUNT(*) FROM t_sql_example   WHERE ds_id=2;  -- 期望 {expected_counts['examples']}")
    out.append("--   SELECT COUNT(*) FROM t_table_dict WHERE ds_id=1;  -- 必须仍是 9（demo 未被破坏）")
    out.append("--   SELECT COUNT(*) FROM t_glossary  WHERE ds_id=1;   -- 必须仍是 17（或在 0004 里回填为 1 后仍是 17）")
    out.append("-- =============================================================")
    return "\n".join(out) + "\n"


def build_org_sql(raw_org: list[dict], org_tree_entries: list[dict]) -> str:
    """可选：组织树写入 t_code_dict(code_type='ORG')。

    说明：0003 没有独立的组织树表；docs/16 Layer4 曾建议复用 t_code_dict。
    但 t_code_dict 没有 id_path/level 字段，会丢层级信息，因此本文件标为 optional，等 Lead 决定是否执行。
    """
    rows = []
    for org in raw_org:
        if not org.get("id"):
            continue
        rows.append(
            {
                "code_value": str(org["id"]),
                "code_name": (org.get("name") or org["id"])[:255],
                "parent_value": str(org["pid"]) if org.get("pid") else None,
            }
        )
    lines = [
        "-- =============================================================",
        "-- 【可选】epmp 组织树写入 t_code_dict（code_type='ORG'），共 %d 个节点" % len(rows),
        "-- 由 migrate_knowledge.py 生成；是否执行等 Lead / 后端确认（更推荐后续加 t_org_dict 专用表）",
        "-- 局限：t_code_dict 没有 id_path/level 字段，层级路径信息会丢失；org_no → 名称映射可用",
        "-- 幂等：先删 ds_id=2 AND code_type='ORG'，再插入",
        "-- =============================================================",
        "SET NAMES utf8mb4;",
        "START TRANSACTION;",
        f"DELETE FROM `t_code_dict` WHERE `ds_id` = {DS_ID} AND `code_type` = 'ORG';",
    ]
    lines.extend(
        _insert_batches(
            "t_code_dict",
            ["ds_id", "code_type", "code_value", "code_name", "parent_value", "source", "review_status"],
            [
                dict(
                    row,
                    ds_id=DS_ID,
                    code_type="ORG",
                    source="SYNC",
                    review_status=1,
                )
                for row in rows
            ],
            chunk_size=200,
        )
    )
    lines.extend(["COMMIT;", ""])
    return "\n".join(lines)


def validate_sql_parse(sql: str) -> list[str]:
    """用 sqlglot(MySQL) 逐条解析生成的 SQL，做语法自检（不连库、不执行）。"""
    import sqlglot

    from app.tools import migrate_epmp as migrator

    body = "\n".join(line for line in sql.splitlines() if not line.lstrip().startswith("--"))
    statements = [s.strip() for s in migrator._split_by_semicolon(body) if s.strip()]
    errors: list[str] = []
    for stmt in statements:
        try:
            sqlglot.parse(stmt, read="mysql")
        except Exception as exc:  # noqa: BLE001
            head = stmt.split(None, 1)[0][:24] if stmt.split() else "?"
            errors.append(f"SQL 语法自检失败（{head}…）：{str(exc).splitlines()[0][:200]}")
    return errors


def validate_sql_safety(sql: str) -> list[str]:
    """自检：确保导入 SQL 绝不动 ds_id=1 / demo 数据（只看可执行语句，忽略注释）。"""
    errors: list[str] = []
    code_lines = [
        line for line in sql.splitlines()
        if line.strip() and not line.lstrip().startswith("--")
    ]
    code = "\n".join(code_lines)
    lowered = code.lower()
    if re.search(r"ds_id\s*=\s*1(?!\d)", lowered):
        errors.append("出现 ds_id = 1 的过滤条件（禁止触碰 demo 数据）")
    if re.search(r"ds_id\s*!=\s*2", lowered):
        errors.append("出现 ds_id != 2 的条件")
    if "t_glossary" in lowered and f"delete from `t_glossary` where `ds_id` = {DS_ID}" not in lowered:
        errors.append("t_glossary 缺少 ds_id=2 的幂等清理")
    if "t_sql_example" in lowered and f"delete from `t_sql_example` where `ds_id` = {DS_ID}" not in lowered:
        errors.append("t_sql_example 缺少 ds_id=2 的幂等清理")
    if re.search(r"^\s*update\s+`?t_", lowered, re.M):
        errors.append("出现 UPDATE 语句（导入包应只用 upsert/insert/delete）")
    # 所有写入的知识库表都必须显式带 ds_id 列
    for table in ("t_table_dict", "t_column_dict", "t_code_dict", "t_glossary", "t_sql_example"):
        if f"insert into `{table}`" in lowered and "`ds_id`" not in lowered.split(f"insert into `{table}`")[1][:200]:
            errors.append(f"{table} 的 INSERT 缺少 ds_id 列")
    return errors


# ---------------------------------------------------------------------------
# 报告
# ---------------------------------------------------------------------------
def _md_table(headers: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |")
    return "\n".join(lines)


def build_report(
    table_rows: list[dict],
    column_rows: list[dict],
    code_rows: list[dict],
    glossary_rows: list[dict],
    example_rows: list[dict],
    eval_questions: list[dict],
    sql_errors: list[str],
    sql_parse_errors: list[str],
    eval_errors: list[str],
    data: dict,
) -> str:
    pool = data["pool"]
    out: list[str] = []
    out.append("# M2 epmp 知识库导入包说明（ds_id=2，独立知识库）")
    out.append("")
    out.append(f"**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    out.append("**目标**：按 `docs/17-多知识库设计.md`（ADR-004）建立 `ds_id=2` 的 epmp 独立知识库，**不覆盖 ds_id=1 的 demo 知识库**。")
    out.append("**原则**：本工具只生成 SQL，未执行；执行由 Lead 在 alembic 0003/0004 完成后进行。")
    out.append("")
    out.append("## 0. 产物与行数")
    out.append("")
    out.append(_md_table(
        ["文件/表", "行数", "说明"],
        [
            ["`seed/epmp/knowledge-import.sql`", "—", "主导入 SQL（幂等，可重复执行）"],
            ["  t_datasource", 1, "id=2 营销库(epmp) → epmp_mock（epmp_ro 只读账号）"],
            ["  t_table_dict", len(table_rows), "84 张表池表，pool_status=1"],
            ["  t_column_dict", len(column_rows), "84 张表全部字段（有注释 → review_status=1）"],
            ["  t_code_dict", len(code_rows), f"{len({r['code_type'] for r in code_rows})} 种 code_type，来自 m_p_code（take_effect_flag=1）"],
            ["  t_glossary", len(glossary_rows), f"epmp 专属口径（enabled=1 共 {sum(1 for g in glossary_rows if g['enabled'])} 条；enabled=0 共 {sum(1 for g in glossary_rows if not g['enabled'])} 条）"],
            ["  t_sql_example", len(example_rows), "范例库（usableStrict 且 verified=0）"],
            ["`seed/eval-questions-epmp.jsonl`", len(eval_questions), "评测集 30 题（EASY 10 / MEDIUM 12 / HARD 8）"],
            ["`seed/epmp/org-tree-import.optional.sql`", len(data["raw_org"]), "可选：组织树写 t_code_dict(code_type='ORG')，待确认"],
            ["`import/epmp/knowledge-import-manifest.json`", "—", "机器可读行数/自检结果"],
        ],
    ))
    out.append("")
    out.append("## 1. 硬约束与前置条件（执行前必须确认）")
    out.append("")
    out.append("1. **禁止触碰 ds_id=1**：本 SQL 所有 DELETE 都带 `ds_id = 2`；表/字段/代码用 `ON DUPLICATE KEY UPDATE`（唯一键含 ds_id），不会改到 demo 行。")
    out.append("2. **⏳ 等待 `0004_glossary_scope` 迁移**（后端在做）：`t_glossary.ds_id` 改为 **NOT NULL DEFAULT 0（0=全局）**，唯一键从 `uk_term(term)` 改为 **`(term, ds_id)`**，现有 17 条 demo 口径回填 **ds_id=1**。本 SQL 已按新结构写：口径全部显式 `ds_id=2`、术语用自然名（欠费/应收电费…），不改名避开冲突。**0004 完成前执行会报 `Duplicate entry`。**")
    out.append("3. **`t_table_dict.pool_status` 必须显式写 1**：后端该字段默认 0，直接导表字典不写会导致 84 张表不进 prompt（等于白导）。本 SQL 每条表字典 INSERT 都带 `pool_status=1`。")
    out.append("4. **数据源密码**：`t_datasource.password_enc` 目前按任务要求写明文 `epmp_ro_2026`；M3 的 Fernet 加密在运行时处理，执行后请确认 `GET /api/admin/datasources` 能正常解密/试连。")
    out.append("5. **数据源不抢默认**：`id=2 / is_default=0`，验证通过后再由 Lead 切换默认知识库。")
    out.append("6. **epmp_ro 账号**：已由 Lead 建好，只允许 SELECT `epmp_mock`；试跑档位为 docs/17 §5 的 `SCHEMA`（只 EXPLAIN，不返回数据）。")
    out.append("")
    if sql_errors or sql_parse_errors or eval_errors:
        out.append("### ⚠️ 自检问题")
        for err in sql_errors + sql_parse_errors + eval_errors:
            out.append(f"- {err}")
        out.append("")
    else:
        out.append("### ✅ 自检结果")
        out.append("")
        out.append("- SQL 安全自检通过：只操作 ds_id=2；所有写入知识库的 INSERT 显式带 ds_id；无 UPDATE，DELETE 均限定 ds_id=2。")
        out.append("- SQL 语法自检通过：sqlglot(MySQL) 逐条解析生成的语句，无语法错误。")
        out.append("- 评测集自检通过：30 题、难度 10/12/8、表池内、`mustContain` 均出现在对应 SQL 中。")
        out.append("")
    out.append("## 2. 口径字典（最重要的部分：从 66 条真实 SQL 反推）")
    out.append("")
    out.append("### 2.1 已启用（enabled=1）")
    out.append("")
    rows = []
    for item in glossary_rows:
        if not item["enabled"]:
            continue
        rows.append([item["term"], item["synonyms"] or "—", _truncate(item["definition"], 150),
                     _truncate(item["sql_hint"], 110)])
    out.append(_md_table(["术语", "同义词", "定义（截断）", "SQL 片段（截断）"], rows))
    out.append("")
    out.append("### 2.2 ⚠️ 待甲方确认（enabled=0，未进 prompt）")
    out.append("")
    rows = []
    for item in glossary_rows:
        if item["enabled"]:
            continue
        rows.append([item["term"], _truncate(item["definition"], 180), _truncate(item["sql_hint"], 100)])
    out.append(_md_table(["术语", "为什么不确定", "拟用 SQL 片段"], rows))
    out.append("")
    out.append("> 重点已写进口径：**欠费/应收电费必须把 `m_a_rcvbl_flow`（现表）与 `m_a_rcvbl_flow_arc`（归档表）UNION ALL 合并**——现表先 `id NOT IN (SELECT id FROM 归档表)` 排除已归档，再 UNION ALL 归档表；否则欠费金额会静默少一截。")
    out.append("")
    out.append("## 3. 枚举字典要点（t_code_dict）")
    out.append("")
    out.append(f"- 共 **{len({r['code_type'] for r in code_rows})} 种 code_type / {len(code_rows)} 条**有效代码值；全部来自生产库 `m_p_code`，已过滤 `take_effect_flag=1`。")
    out.append("- ⚠️ **`elecTypeCode` 真实值是 905/445/507 这类 3 位业务码**（如 100=大工业用电、200=居民生活用电、400=工商业用电），不是 DDL 注释里写的 01/02/03 顺序码；`psVoltCode` 是 AC00101 这种编码。**DDL 注释是过时的标准文档，真实数据已演进——一律以库（t_code_dict）为准，DDL 只作参考。**")
    out.append("- schema 注入时按字段 `_code` 后缀推断 code_type，优先查本表；查不到再退回 `t_column_enum`。")
    out.append("")
    out.append("## 4. 范例库说明（t_sql_example）")
    out.append("")
    out.append(f"- 共 **{len(example_rows)} 条**，全部来自 `usableStrict=true`（严格语义可执行）、且 `reconstructed=false` 的语句；每个 SQL 单元取 1 条代表。")
    out.append("- `verified=0`：还没在真实有数据的库跑过（当前只有 epmp_mock 结构库，只能 EXPLAIN）——**不能把“已验证”给甲方看**。")
    out.append("- question 已按运维口吻人工改写（重点单元有覆盖表，其余按“机构+账期+指标”规则生成），入 few-shot 前建议再过一遍。")
    domains: dict[str, int] = {}
    for ex in example_rows:
        domains[ex["domain"]] = domains.get(ex["domain"], 0) + 1
    out.append("- 业务域分布：" + "、".join(f"{k} {v}" for k, v in sorted(domains.items())))
    out.append("")
    out.append("## 5. 评测集说明（seed/eval-questions-epmp.jsonl）")
    out.append("")
    synthetic_count = sum(1 for spec in EVAL_QUESTIONS if not spec.get("draft_id"))
    out.append(f"- 30 题：EASY 10 / MEDIUM 12 / HARD 8；从 M1 的 50 题草案润色，另补了 {synthetic_count} 道单表/两表 EASY 题覆盖基础能力。")
    out.append("- 已剔除依赖 `tmp_prc.*`、`hbase`、BI 占位符的题；`expectTables` 全部是 84 张表池内的真实表名，`mustContain` 是关键字段。")
    out.append("- 每题带 `note` 说明考察点，重点题覆盖：欠费 union 归档、实收/预收流水、快照电价一致性、枚举中文化、Top N 的 LIMIT 规则。")
    out.append("")
    out.append("## 6. 待甲方确认清单")
    out.append("")
    out.append("### 6.1 口径不确定（已标 enabled=0，未启用）")
    rows = [[g["term"], _truncate(g["definition"], 140)] for g in glossary_rows if not g["enabled"]]
    out.append(_md_table(["术语", "不确定点"], rows))
    out.append("")
    out.append("### 6.2 缺注释字段（待审 review_status=0）")
    uncommented = [r for r in column_rows if r["review_status"] == 0]
    by_table: dict[str, int] = {}
    for row in uncommented:
        by_table[row["table_name"]] = by_table.get(row["table_name"], 0) + 1
    out.append(f"84 张表池里共 **{len(uncommented)} 个字段无注释**（其中甲方 DDL 26 张表里 20 个）；按表分布 Top 10：")
    out.append("")
    top = sorted(by_table.items(), key=lambda kv: -kv[1])[:10]
    out.append(_md_table(["表", "无注释字段数"], [[t, c] for t, c in top]))
    out.append("")
    out.append("明细（前 40 个）：" + "、".join(f"{r['table_name']}.{r['column_name']}" for r in uncommented[:40]))
    out.append("")
    out.append("### 6.3 表注释相同、需要区分的表")
    by_comment: dict[str, list[str]] = {}
    for row in table_rows:
        if row["table_comment"]:
            by_comment.setdefault(row["table_comment"], []).append(row["table_name"])
    dup_groups = [(c, names) for c, names in by_comment.items() if len(names) > 1]
    if dup_groups:
        rows = [[",".join(names), _truncate(comment, 80)] for comment, names in dup_groups]
        out.append(f"共 {len(dup_groups)} 组表注释完全相同：导入时已对 `_arc` 归档表加「（归档）」/对应现表加「（现表）」后缀区分；模型仍可能混淆，建议甲方确认中文名。")
        out.append("")
        out.append(_md_table(["表", "相同注释（截断）"], rows))
    else:
        out.append("（无）")
    out.append("")
    out.append("### 6.4 其他待确认")
    out.append("")
    missing_cn = [r["table_name"] for r in table_rows if not r["business_name"]]
    out.append(f"1. **表中文名缺失（{len(missing_cn)} 张）**：{'、'.join(missing_cn)}（生产库无表注释，需人工命名）。")
    suffix_unmapped = [
        r for r in column_rows
        if r["column_name"].lower().endswith(("_code", "_flag", "_mode", "_status", "_type"))
        and r["is_enum"] == 0
    ]
    out.append(f"2. **疑似枚举但未匹配到 code_type 的字段 {len(suffix_unmapped)} 个**（如 {', '.join(r['table_name'] + '.' + r['column_name'] for r in suffix_unmapped[:6])}）；这批字段没有进 t_code_dict 映射，schema 注入时无法展开枚举，建议后续补采 m_p_code。")
    out.append("3. **生成列识别范围**：`is_generated` 只标了 DDL 里能看到的 `m_c_cons.cons_tail_no`、`m_c_meter.made_no_int`；其余 58 张表没有 DDL，dump 未采集 `EXTRA` 字段，无法判断生成列（低风险，仅 84 张池内 DDL 表包含生成列）。")
    out.append("4. **`两保户查询.sql` 名不副实**：SQL 实际是对 `m_e_cons_prc_amt_arc.amt_type='11'` 的电费/电量汇总，并没有过滤低收入/五保户字段（`m_c_cons.low_income`），所以未写“两保户”口径；请甲方确认两保户的权威过滤条件。")
    out.append("5. **组织树存储方式未定**：`import/epmp/org-tree.json`（831 节点，达州 5100150 / id_path=510/51001/5100150/）已就绪，但 0003 没建组织树表；`seed/epmp/org-tree-import.optional.sql` 提供临时方案（写 `t_code_dict code_type='ORG'`，会丢 id_path/level）。**建议后续加 `t_org_dict` 专用表**。")
    out.append("")
    out.append("## 7. 执行顺序与验证 SQL")
    out.append("")
    out.append("```powershell")
    out.append("# 0) 前置：0003 已升级；0004_glossary_scope 已完成（ds_id NOT NULL DEFAULT 0，唯一键 (term, ds_id)，demo 17 条口径已归 ds_id=1）")
    out.append("cd D:\\临时文件夹\\sqlgen")
    out.append("& 'D:\\study\\App\\Mysql\\bin\\mysql.exe' -uroot -proot123 sqlgen < seed\\epmp\\knowledge-import.sql")
    out.append("# 可选：确认组织树方案后再执行")
    out.append("# & 'D:\\study\\App\\Mysql\\bin\\mysql.exe' -uroot -proot123 sqlgen < seed\\epmp\\org-tree-import.optional.sql")
    out.append("```")
    out.append("")
    out.append("```sql")
    out.append("-- 行数验证（期望值见 §0）")
    out.append("SELECT 'table' t, COUNT(*) c FROM t_table_dict WHERE ds_id=2")
    out.append("UNION ALL SELECT 'column', COUNT(*) FROM t_column_dict WHERE ds_id=2")
    out.append("UNION ALL SELECT 'code',   COUNT(*) FROM t_code_dict   WHERE ds_id=2")
    out.append("UNION ALL SELECT 'glossary', COUNT(*) FROM t_glossary  WHERE ds_id=2")
    out.append("UNION ALL SELECT 'example', COUNT(*) FROM t_sql_example WHERE ds_id=2;")
    out.append("")
    out.append("-- demo 未被破坏（关键回归）")
    out.append("SELECT COUNT(*) FROM t_table_dict  WHERE ds_id=1;   -- 期望 9")
    out.append("SELECT COUNT(*) FROM t_column_dict WHERE ds_id=1;   -- 期望 57")
    out.append("SELECT COUNT(*) FROM t_glossary    WHERE ds_id=1;   -- 期望 17")
    out.append("SELECT COUNT(*) FROM t_sql_example WHERE ds_id=1;   -- 期望 20")
    out.append("SELECT id,name,display_name,is_default,enabled,sort_no FROM t_datasource ORDER BY id; -- id=1 demo 仍在且 is_default=1")
    out.append("")
    out.append("-- 抽检：欠费口径关键字必须能命中归档表")
    out.append("SELECT term, enabled, sql_hint FROM t_glossary WHERE ds_id=2 AND term IN ('欠费','应收电费','总欠费','现表与归档表合并');")
    out.append("-- 抽检：elecTypeCode 是 3 位码")
    out.append("SELECT code_value, code_name FROM t_code_dict WHERE ds_id=2 AND code_type='elecTypeCode' AND code_value IN ('100','200','905') ORDER BY code_value;")
    out.append("```")
    out.append("")
    out.append("## 8. 回滚")
    out.append("")
    out.append("```sql")
    out.append("START TRANSACTION;")
    out.append("DELETE FROM t_sql_example WHERE ds_id=2;")
    out.append("DELETE FROM t_glossary    WHERE ds_id=2;")
    out.append("DELETE FROM t_code_dict   WHERE ds_id=2;")
    out.append("DELETE FROM t_column_dict WHERE ds_id=2;")
    out.append("DELETE FROM t_table_dict  WHERE ds_id=2;")
    out.append("DELETE FROM t_datasource  WHERE id=2;")
    out.append("COMMIT;")
    out.append("-- 回滚后 demo 数据应保持不变")
    out.append("```")
    out.append("")
    out.append("## 9. 导入后给后端的接线提示（不在本任务范围）")
    out.append("")
    out.append("1. `schema_context` 按 ds_id 分别加载缓存（docs/17 §4.2），84 张表全量注入约 2~3MB 内存，可直接全量。")
    out.append("2. 会话绑定 ds_id（首问传 knowledgeBaseId=2，未传用 is_default=1 的 demo）；追问沿用会话 ds_id。")
    out.append("3. 试跑档位扩展 `SCHEMA`（只 EXPLAIN epmp_mock）；前端状态徽章显示「结构已校验」而不是「已验证」。")
    out.append("4. 口径注入：查当前 ds_id 的口径 + `ds_id=0`（全局）的口径，库特有优先（docs/17 §7 R5；0004 后 0 表示全局，不再是 NULL）。")
    out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def generate_all(
    import_dir: Path = IMPORT_DIR,
    seed_epmp_dir: Path = SEED_EPMP_DIR,
    seed_dir: Path = SEED_DIR,
    dry_run: bool = False,
) -> dict:
    """生成全部 M2 产物；返回 manifest。dry_run=True 只计算不写盘。"""
    data = load_inputs(import_dir)
    pool_names = {t["tableName"].lower() for t in data["pool"]["tables"]}
    table_rows = build_table_rows(data["pool"], data["tables"], data["raw_tables"])
    column_rows = build_column_rows(
        data["pool"], data["tables"], data["raw_columns"], data["sql"], data["codes"], data.get("ddl_tables")
    )
    code_rows = build_code_rows(data["codes"], data["raw_codes"])
    glossary_rows = [dict(item) for item in GLOSSARY_ENTRIES]
    example_rows = build_example_rows(data["sql"], data["raw_org"])
    eval_questions, eval_errors = build_eval_questions(data["sql"], data["drafts"], pool_names)

    expected_counts = {
        "tables": len(table_rows),
        "columns": len(column_rows),
        "codes": len(code_rows),
        "glossary": len(glossary_rows),
        "examples": len(example_rows),
        "eval": len(eval_questions),
    }
    sql_text = build_sql(table_rows, column_rows, code_rows, example_rows, glossary_rows, expected_counts)
    sql_errors = validate_sql_safety(sql_text)
    sql_parse_errors = validate_sql_parse(sql_text)
    org_sql = build_org_sql(data["raw_org"], data["org"]["orgs"])
    eval_text = "\n".join(json.dumps(q, ensure_ascii=False) for q in eval_questions) + "\n"
    report = build_report(
        table_rows, column_rows, code_rows, glossary_rows, example_rows, eval_questions,
        sql_errors, sql_parse_errors, eval_errors, data,
    )
    manifest = {
        "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "dsId": DS_ID,
        "counts": expected_counts,
        "glossary": {
            "total": len(glossary_rows),
            "enabled": sum(1 for g in glossary_rows if g["enabled"]),
            "disabled": [g["term"] for g in glossary_rows if not g["enabled"]],
            "conflictWithDemoTerms": [g["term"] for g in glossary_rows if g["term"] in DEMO_GLOSSARY_TERMS],
        },
        "eval": {
            "total": len(eval_questions),
            "difficulty": {lvl: sum(1 for q in eval_questions if q["difficulty"] == lvl)
                           for lvl in ("EASY", "MEDIUM", "HARD")},
        },
        "selfCheck": {
            "sqlErrors": sql_errors,
            "sqlParseErrors": sql_parse_errors,
            "evalErrors": eval_errors,
        },
        "files": {
            "sql": str(seed_epmp_dir / MAIN_SQL_FILE),
            "eval": str(seed_dir / EVAL_FILE),
            "orgOptional": str(seed_epmp_dir / ORG_OPTIONAL_FILE),
            "report": str(import_dir / REPORT_FILE),
        },
    }
    if not dry_run:
        _write_text(seed_epmp_dir / MAIN_SQL_FILE, sql_text)
        _write_text(seed_epmp_dir / ORG_OPTIONAL_FILE, org_sql)
        _write_text(seed_dir / EVAL_FILE, eval_text)
        _write_text(import_dir / REPORT_FILE, report)
        _write_text(import_dir / MANIFEST_FILE, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成 epmp 知识库导入包（ds_id=2，只生成不执行）")
    parser.add_argument("--dry-run", action="store_true", help="只计算行数与自检，不写文件")
    args = parser.parse_args(argv)

    manifest = generate_all(dry_run=args.dry_run)
    print("=" * 78)
    print("epmp 知识库导入包（ds_id=2）生成完成" + ("（dry-run，未写文件）" if args.dry_run else ""))
    print("=" * 78)
    counts = manifest["counts"]
    print(f"  t_datasource   1 行（id=2 营销库(epmp)）")
    print(f"  t_table_dict   {counts['tables']} 行")
    print(f"  t_column_dict  {counts['columns']} 行")
    print(f"  t_code_dict    {counts['codes']} 行（{manifest['glossary']['total']} 条口径另行统计）")
    print(f"  t_glossary     {counts['glossary']} 条（enabled={manifest['glossary']['enabled']}，disabled={len(manifest['glossary']['disabled'])}）")
    print(f"  t_sql_example  {counts['examples']} 条")
    print(f"  评测集         {counts['eval']} 题（{manifest['eval']['difficulty']}）")
    print()
    if manifest["selfCheck"]["sqlErrors"] or manifest["selfCheck"]["sqlParseErrors"] or manifest["selfCheck"]["evalErrors"]:
        print("⚠️ 自检问题：")
        for err in (
            manifest["selfCheck"]["sqlErrors"]
            + manifest["selfCheck"]["sqlParseErrors"]
            + manifest["selfCheck"]["evalErrors"]
        ):
            print("  -", err)
        return 1
    print("✅ 自检通过：SQL 语法可解析、只操作 ds_id=2、未触碰 demo 数据、评测集 30 题分布正确")
    print("   待确认口径：" + "、".join(manifest["glossary"]["disabled"]))
    if not args.dry_run:
        print(f"\n产物：seed/epmp/{MAIN_SQL_FILE}、seed/{EVAL_FILE}、import/epmp/{REPORT_FILE}")
    print("\n提醒：本工具不执行 SQL；执行前需等 0004_glossary_scope 迁移完成（见报告 §1）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
