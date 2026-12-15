"""migrate_knowledge_v2 单测：M3 口径/范例补强包（不连库、不执行 SQL）。

覆盖：
- 15 条场景化口径：唯一性/不与 demo 同术语/关键表链路/欠费 union 提示
- 12 条范例：来源/标记/过滤 index hint/覆盖 #9/#17/#18/#27/#28/#29/#30
- 生成 SQL 的安全性（只写 ds_id=2、幂等清理、无 ds_id=1/UPDATE）与语法可解析
"""

import json
import re
from pathlib import Path

import pytest

from app.tools import migrate_knowledge as m2
from app.tools import migrate_knowledge_v2 as v2

IMPORT_DIR = Path(__file__).resolve().parents[2] / "import" / "epmp"

# demo 知识库（ds_id=1）已有口径术语，epmp 不能同名覆盖（0004 后按 (term, ds_id) 共存）
DEMO_TERMS = {
    "欠费", "应收电费", "实收电费", "违约金", "电费回收率", "专变用户", "台区线损率",
    "供电量", "售电量", "销户", "客户数", "欠费率", "欠费用户占比", "供电所归属",
    "账期", "环比", "平均电价",
}


# ---------------------------------------------------------------------------
# 口径
# ---------------------------------------------------------------------------
def test_glossary_v2_basic_quality():
    rows = v2.build_glossary_rows()
    assert len(rows) == 15
    terms = [row["term"] for row in rows]
    assert len(terms) == len(set(terms)), "口径术语不能重复"
    assert not (set(terms) & DEMO_TERMS), "不能与 demo 已有术语同名（否则会改到 ds_id=1）"
    for row in rows:
        assert row["enabled"] == 1, f"{row['term']} 应为可启用"
        assert row["definition"].strip(), row["term"]
        assert row["sql_hint"].strip(), row["term"]
        assert row["related_tables"].strip(), row["term"]
        assert row["eval_ids"], row["term"]


def test_glossary_v2_required_chains():
    by_term = {row["term"]: row for row in v2.build_glossary_rows()}

    def text(term: str) -> str:
        item = by_term[term]
        return (item["definition"] + " " + item["sql_hint"] + " " + item["related_tables"]).lower()

    # #27：欠费类必须写清“现表 + 归档表 union all”
    for term in ("欠费金额计算（含归档）", "欠费冻结用户", "总欠费冻结", "欠费客户清单"):
        assert "m_a_rcvbl_flow_arc" in text(term), term
        assert "union all" in text(term), term
    assert "rcvbl_penalty" in text("违约金计算（含归档）")

    # #29：线损链路 + 考核表过滤
    line_loss = text("线损电量明细") + text("去除考核表")
    for fragment in ("m_e_mp_para_snap_arc", "m_e_mp_pq_arc", "settle_apq", "m_c_mp", "ref_meter_flag"):
        assert fragment in line_loss, fragment

    # #30：发电→共用用户链路
    gen = text("发电用户档案") + text("发电共用用户关联")
    for fragment in ("m_c_fc_gc", "m_c_fc_gn", "m_c_fc_gn_mp_rela", "m_c_meter_mp_rela", "cm.cons_id"):
        assert fragment in gen, fragment

    # #9：市场化类型走 m_c_cons.cons_market_type，不用 market_userinfo
    market = text("市场化类型")
    assert "cons_market_type" in market
    assert "m_c_market_userinfo" in market and "不要用" in by_term["市场化类型"]["definition"]

    # #28：钱包余额公式 + 用 ac_org join，不硬编码
    wallet = text("钱包可用余额") + text("供电所名称映射")
    for fragment in ("prepay_bal", "prepay_amt", "ac_org", "case when"):
        assert fragment in wallet, fragment

    # #17：快照电价一致性用 para_vn，且说明 m_e_consprc_snap_arc 没有 para_vn
    snapshot = by_term["快照算费电价一致性"]
    assert "para_vn" in snapshot["definition"]
    assert "没有 para_vn" in snapshot["definition"]

    # #18：连续为 0 必须排除销户
    zero = by_term["抄表电量连续为零"]["definition"]
    assert "status_code" in zero and "销户" in zero


def test_glossary_v2_covers_all_knowledge_gaps():
    rows = v2.build_glossary_rows()
    examples = v2.build_example_rows(v2._load_sql_payload())[0]
    covered = set()
    for row in rows:
        covered.update(row["eval_ids"])
    for row in examples:
        covered.update(row["eval_ids"])
    assert {9, 17, 18, 27, 28, 29, 30} <= covered


# ---------------------------------------------------------------------------
# 范例
# ---------------------------------------------------------------------------
def test_examples_v2_rows():
    sql_payload = v2._load_sql_payload()
    rows, warnings = v2.build_example_rows(sql_payload)
    assert warnings == []
    assert len(rows) == 12
    allowed_domains = {"客户档案", "电费", "电量", "计量", "台区", "其他"}
    for row in rows:
        assert row["question"].strip()
        assert row["sql_text"].strip()
        assert row["tables_used"].strip()
        assert row["domain"] in allowed_domains
        assert row["source"] == "IMPORT"
        assert row["verified"] == 0
        assert row["enabled"] == 1
        assert row["created_by"] == v2.CREATED_BY
        assert row["eval_ids"]
    # 欠费相关至少 3 条且含 union all 的范例
    union_examples = [row for row in rows if "union all" in row["sql_text"].lower()]
    assert len(union_examples) >= 3
    # 人工整理的市场化/钱包范例
    market = next(row for row in rows if "cons_market_type" in row["sql_text"])
    assert "m_c_market_userinfo" not in market["sql_text"]
    wallet = next(row for row in rows if "可用钱包余额" in row["sql_text"])
    assert "prepay_bal" in wallet["sql_text"] and "ac_org" in wallet["sql_text"]
    assert "CASE" not in wallet["sql_text"].upper()  # 不教硬编码 CASE org_no
    # 范例 SQL 必须能解析
    import sqlglot

    for row in rows:
        sqlglot.parse(row["sql_text"], read="mysql")


def test_examples_v2_source_units_exist_and_flags():
    sql_payload = v2._load_sql_payload()
    units = {unit["id"]: unit for unit in sql_payload["units"]}
    rows, _ = v2.build_example_rows(sql_payload)
    unit_rows = [row for row in rows if row["unit_id"]]
    curated = [row for row in rows if not row["unit_id"]]
    assert len(curated) == 2
    for row in unit_rows:
        assert row["unit_id"] in units
        unit = units[row["unit_id"]]
        assert row["reconstructed"] == unit["reconstructed"]
        # 清理过 index hint，范例不应再教 force index
        assert "force index" not in row["sql_text"].lower()
    assert sum(1 for row in rows if row["reconstructed"]) == 6


# ---------------------------------------------------------------------------
# 生成 SQL 的安全 / 幂等 / 语法
# ---------------------------------------------------------------------------
def test_generated_glossary_sql_is_safe_and_idempotent():
    rows = v2.build_glossary_rows()
    sql = v2.build_glossary_sql(rows)
    assert v2.validate_sql(sql, "glossary-v2") == []
    assert sql.count("INSERT INTO `t_glossary`") == 15
    assert "DELETE FROM `t_glossary` WHERE `ds_id` = 2 AND `term` IN (" in sql
    assert "START TRANSACTION;" in sql and "COMMIT;" in sql
    assert "ds_id = 1" not in sql
    # 幂等：再生成一次（去掉时间戳行）内容一致
    sql2 = v2.build_glossary_sql(rows)
    strip = lambda s: "\n".join(line for line in s.splitlines() if not line.startswith("-- 生成时间"))
    assert strip(sql) == strip(sql2)


def test_generated_examples_sql_is_safe_and_idempotent():
    rows, _ = v2.build_example_rows(v2._load_sql_payload())
    sql = v2.build_examples_sql(rows)
    assert v2.validate_sql(sql, "examples-v2") == []
    assert sql.count("INSERT INTO `t_sql_example`") == 12
    assert "DELETE FROM `t_sql_example` WHERE `ds_id` = 2 AND `created_by` = 'migrate_knowledge_v2';" in sql
    assert "ds_id = 1" not in sql
    # 每行 insert 都显式 ds_id=2
    assert sql.count("VALUES (2,") == 12


def test_validate_sql_catches_demo_touch():
    bad = "UPDATE t_glossary SET enabled=1 WHERE ds_id=1;"
    errors = v2.validate_sql(bad, "x")
    assert any("ds_id=1" in e for e in errors)
    assert any("UPDATE" in e for e in errors)


@pytest.mark.skipif(not (IMPORT_DIR / "sql-candidates.json").exists(), reason="M1 产物不存在")
def test_generate_dry_run_manifest():
    manifest = v2.generate(dry_run=True)
    assert manifest["counts"] == {"glossaryAdded": 15, "examplesAdded": 12}
    assert manifest["selfCheck"]["errors"] == []
    assert manifest["warnings"] == []
    for eid in ("9", "17", "18", "27", "28", "29", "30"):
        assert manifest["evalCoverage"][eid], f"错题 #{eid} 没有任何口径/范例覆盖"


@pytest.mark.skipif(not (IMPORT_DIR / "sql-candidates.json").exists(), reason="M1 产物不存在")
def test_report_contains_mapping_and_advice():
    manifest = v2.generate(dry_run=True)
    report_path = IMPORT_DIR / "M3-知识补强说明.md"
    if not report_path.exists():
        pytest.skip("报告尚未落盘")
    report = report_path.read_text(encoding="utf-8")
    for i in (9, 17, 18, 27, 28, 29, 30):
        assert f"#{i}" in report
    # 评测期望修改建议（Lead 会据此改评测集）
    assert "#11" in report and "#12" in report and "#21" in report and "#22" in report
    assert "80%" in report
    assert "glossary-v2.sql" in report and "examples-v2.sql" in report
