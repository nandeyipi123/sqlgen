"""M33-O11-B：eval_run 升级单测（纯函数 + 假数据集，不调 LLM、不写库）。

覆盖：
- 旧评测集（无 expectColumns/expectOrgNos/forbidPatterns/expectJoinTables）口径与旧版一致
- SCHEMA_OK / OK 均视为可执行
- expectColumns 全含/缺列/覆盖率；expectOrgNos；forbidPatterns；expectJoinTables
- NULL AS 占位识别与计数
- 新总览指标与 summary JSON、对比表、报告 §1/§4
- --keep-mode 参数与档位说明；evaluate_one 的事件流（mock orchestrator）
"""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.tools import eval_run as E

SEED_DIR = Path(__file__).resolve().parents[2] / "seed"

# 旧评测集的必备字段（M33 之前）
LEGACY_ITEM_KEYS = ("id", "question", "expectTables", "expectFields", "mustContain", "difficulty")
# 旧版 _group_stats 的键（口径必须保持不变）
LEGACY_STATS_KEYS = (
    "total",
    "first_pass",
    "correct",
    "executable",
    "table_hit",
    "field_hit",
    "contain_hit",
    "avg_elapsed_ms",
    "avg_tokens",
    "total_cost",
    "prompt_tokens",
    "completion_tokens",
)


def _legacy_item(**overrides) -> dict:
    item = {
        "id": 1,
        "question": "上个月城东供电所的欠费客户清单",
        "expectTables": ["m_c_cons"],
        "expectFields": ["m_c_cons.cons_no"],
        "mustContain": ["cons_no"],
        "difficulty": "MEDIUM",
    }
    item.update(overrides)
    return item


def _blind_item(**overrides) -> dict:
    """带 M33-O11-B 新字段的盲测题。"""
    item = {
        "id": 101,
        "question": "请查询组织编号为 5100150 的客户档案，包括列：客户编号、客户名称、应收电费",
        "expectTables": ["m_c_cons"],
        "expectFields": ["m_c_cons.cons_no", "m_c_cons.cons_name"],
        "mustContain": ["cons_no"],
        "expectColumns": ["客户编号", "客户名称", "应收电费"],
        "expectOrgNos": ["5100150"],
        "forbidPatterns": [r"m_c_meter\.mp_id"],
        "expectJoinTables": ["ac_org"],
        "difficulty": "HARD",
        "category": "跨案例组合",
    }
    item.update(overrides)
    return item


SQL_FULL = (
    "SELECT a.cons_no AS 客户编号, a.cons_name AS 客户名称, SUM(a.ysje) AS 应收电费 "
    "FROM m_c_cons a JOIN ac_org o ON o.org_no = a.org_no "
    "WHERE a.org_no LIKE '5100150%' GROUP BY a.cons_no, a.cons_name"
)

SQL_PARTIAL = (
    "SELECT a.cons_no AS 客户编号, a.cons_name AS 客户名称, m_c_meter.mp_id AS 表计编号, "
    "NULL AS 供电单位 FROM m_c_cons a JOIN m_c_meter ON m_c_meter.cons_no = a.cons_no "
    "WHERE a.org_no LIKE '5100150%'"
)


# ---------- 1. 旧口径兼容 ----------
def test_legacy_item_judgement_matches_old_rules():
    """无新字段的旧题：正确/一次成功口径与旧版一致，新维度全部跳过。"""
    item = _legacy_item()
    result = E.judge(
        item,
        sql="SELECT khbh FROM c_khxx",
        tables=["c_khxx"],
        exec_status="OK",
        repair_rounds=0,
    )
    assert result.executable is True
    assert result.table_hit is False  # 期望 m_c_cons，实际只用了 c_khxx
    assert result.correct is False

    hit = E.judge(
        _legacy_item(expectTables=["c_khxx"], expectFields=["c_khxx.khbh"], mustContain=["khbh"]),
        sql="SELECT khbh FROM c_khxx",
        tables=["c_khxx"],
        exec_status="OK",
        repair_rounds=0,
    )
    assert (hit.executable, hit.table_hit, hit.field_hit, hit.contain_hit) == (True, True, True, True)
    assert hit.correct is True and hit.first_pass is True
    # 新维度：未配置 → 跳过（全部 True / 空 / None），不影响 correct
    assert hit.expect_columns == [] and hit.expect_org_nos == []
    assert hit.forbid_patterns == [] and hit.expect_join_tables == []
    assert hit.column_hit is True and hit.column_coverage is None and hit.missing_columns == []
    assert hit.org_hit is True and hit.missing_org_nos == []
    assert hit.antipattern_ok is True and hit.forbid_hits == []
    assert hit.join_hit is True and hit.missing_join_tables == []
    assert hit.null_placeholder is False
    assert hit.failed_dimensions() == []

    # 修复过 → correct 仍 True，但不算一次成功
    repaired = E.judge(
        _legacy_item(expectTables=["c_khxx"], expectFields=["c_khxx.khbh"], mustContain=["khbh"]),
        sql="SELECT khbh FROM c_khxx",
        tables=["c_khxx"],
        exec_status="OK",
        repair_rounds=1,
    )
    assert repaired.correct is True and repaired.first_pass is False


def test_legacy_missing_details_and_old_helpers_unchanged():
    """旧判定函数/缺失明细：字段、片段、表缺失与旧口径一致。"""
    result = E.judge(
        _legacy_item(expectTables=["m_c_cons", "ac_org"], expectFields=["org_no", "m_c_cons.cons_no"]),
        sql="SELECT a.cons_no FROM m_c_cons a",
        tables=["m_c_cons"],
        exec_status="OK",
    )
    assert result.table_hit is False
    assert result.missing_tables == ["ac_org"]
    assert result.field_hit is False
    assert result.missing_fields == ["org_no"]
    # SQL 里含 mustContain 的 cons_no 片段 → 片段命中仍为 True
    assert result.contain_hit is True
    assert result.failed_dimensions() == ["表", "字段"]

    # 旧辅助函数保留：_field_hit / _contain_hit / _missing_fields
    assert E._field_hit("SELECT a.khbh FROM c_khxx a", ["c_khxx.khbh"]) is True
    assert E._field_hit("SELECT 1", ["c_ysdf.qfje"]) is False
    assert E._contain_hit("SELECT qfje FROM c_ysdf", ["qfje"]) is True
    assert E._contain_hit("SELECT 1", ["qfje"]) is False
    assert E._missing_fields("SELECT khbh FROM c_khxx", ["khbh", "khmc"]) == ["khmc"]


# ---------- 2. SCHEMA_OK 兼容 ----------
@pytest.mark.parametrize("exec_status", ["OK", "SCHEMA_OK"])
def test_ok_and_schema_ok_are_equal_executable(exec_status):
    """SCHEMA 档位 EXPLAIN 通过（SCHEMA_OK）与真实试跑通过（OK）都算可执行。"""
    result = E.judge(
        _legacy_item(expectTables=["c_khxx"], expectFields=["c_khxx.khbh"], mustContain=["khbh"]),
        sql="SELECT khbh FROM c_khxx",
        tables=["c_khxx"],
        exec_status=exec_status,
    )
    assert result.executable is True
    assert result.correct is True and result.first_pass is True


@pytest.mark.parametrize("exec_status", ["ERROR", "UNVERIFIED", "SKIPPED", None, ""])
def test_other_statuses_are_not_executable(exec_status):
    result = E.judge(
        _legacy_item(expectTables=["c_khxx"], expectFields=["c_khxx.khbh"], mustContain=["khbh"]),
        sql="SELECT khbh FROM c_khxx",
        tables=["c_khxx"],
        exec_status=exec_status,
    )
    assert result.executable is False
    assert result.correct is False
    assert "可执行" in result.failed_dimensions()


# ---------- 3. expectColumns ----------
def test_expect_columns_full_coverage():
    result = E.judge(
        _blind_item(),
        sql=SQL_FULL,
        tables=["m_c_cons", "ac_org"],
        exec_status="SCHEMA_OK",
    )
    assert result.output_columns == ["客户编号", "客户名称", "应收电费"]
    assert result.column_hit is True
    assert result.missing_columns == []
    assert result.column_coverage == 1.0
    assert result.correct is True


def test_expect_columns_partial_missing_fails_dimension():
    result = E.judge(
        _blind_item(),
        sql=SQL_PARTIAL,
        tables=["m_c_cons", "m_c_meter"],
        exec_status="SCHEMA_OK",
    )
    # 实际输出：客户编号、客户名称、表计编号、供电单位 → 缺「应收电费」
    assert result.column_hit is False
    assert result.missing_columns == ["应收电费"]
    assert result.column_coverage == pytest.approx(2 / 3, abs=1e-3)
    assert result.correct is False
    assert "输出列" in result.failed_dimensions()


def test_expect_columns_normalization_and_containment():
    """引号/反引号/空格归一化；输出别名包含期望别名（如「实收电费(元)」）算命中；
    语义不同的「应收电费 / 实收电费」不算命中。"""
    hit, missing, coverage = E._column_coverage(
        ["`客户编号`", "客户 名称", "实收电费（元）"], ["客户编号", "客户名称", "实收电费"]
    )
    assert (hit, missing) == (True, [])
    assert coverage == 1.0

    hit2, missing2, coverage2 = E._column_coverage(["应收电费"], ["实收电费"])
    assert hit2 is False and missing2 == ["实收电费"] and coverage2 == 0.0

    # 输出列解析失败/为空 → 配置了 expectColumns 就判缺列
    hit3, missing3, coverage3 = E._column_coverage([], ["客户编号"])
    assert (hit3, missing3, coverage3) == (False, ["客户编号"], 0.0)

    # 未配置 expectColumns → 跳过
    assert E._column_coverage(["任意"], []) == (True, [], None)


def test_output_columns_extraction_variants():
    sql = (
        "SELECT a.cons_no AS 客户编号, COUNT(*) AS 笔数, "
        "CASE WHEN a.status_code = '01' THEN '正常' ELSE '其他' END AS 状态, "
        "a.cons_name 客户名称 FROM m_c_cons a"
    )
    assert E._extract_output_columns(sql) == ["客户编号", "笔数", "状态", "客户名称"]
    # 裸列名（无别名）回退列名
    assert E._extract_output_columns("SELECT a.cons_no, a.cons_name FROM m_c_cons a") == [
        "cons_no",
        "cons_name",
    ]
    # CTE / 子查询只取最外层
    assert E._extract_output_columns(
        "WITH t AS (SELECT id, name FROM x) SELECT t.id AS 编号 FROM t"
    ) == ["编号"]
    assert E._extract_output_columns(
        "SELECT x.编号 FROM (SELECT id AS 编号 FROM t) x"
    ) == ["编号"]
    # UNION 取第一个分支（MySQL 结果列名以第一个 SELECT 为准）
    assert E._extract_output_columns(
        "SELECT a AS 甲 FROM t1 UNION ALL SELECT b AS 乙 FROM t2"
    ) == ["甲"]
    # SELECT * / 空 / 解析失败
    assert E._extract_output_columns("SELECT * FROM t") == ["*"]
    assert E._extract_output_columns("") == []
    assert E._extract_output_columns("SELECT FROM WHERE") == []
    # 归一化
    assert E._normalize_column(" 客户 编号 ") == "客户编号"
    assert E._normalize_column("`客户编号`") == "客户编号"
    assert E._normalize_column("实收电费(元)") == E._normalize_column("实收电费（元）")


# ---------- 4. expectOrgNos ----------
def test_expect_org_nos_hit_and_missing():
    item = _blind_item(expectOrgNos=["5100150", "5100170"])
    hit = E.judge(item, sql=SQL_FULL, tables=["m_c_cons", "ac_org"], exec_status="SCHEMA_OK")
    assert hit.org_hit is False  # SQL_FULL 只有 5100150
    assert hit.missing_org_nos == ["5100170"]

    both = SQL_FULL.replace("'5100150%'", "'5100150%' AND a.org_no <> '5100170'")
    hit2 = E.judge(item, sql=both, tables=["m_c_cons", "ac_org"], exec_status="SCHEMA_OK")
    assert hit2.org_hit is True and hit2.missing_org_nos == []
    assert hit2.correct is True

    # 未配置 → 跳过
    plain = E.judge(_legacy_item(), sql="SELECT 1", tables=[], exec_status="OK")
    assert plain.org_hit is True and plain.missing_org_nos == []


# ---------- 5. forbidPatterns ----------
def test_forbid_patterns_hit_and_clean():
    item = _blind_item(
        expectColumns=[],
        expectOrgNos=[],
        expectJoinTables=[],
        expectTables=["m_c_cons", "ac_org"],
        expectFields=["m_c_cons.cons_no"],
        mustContain=["cons_no"],
        forbidPatterns=[r"m_c_meter\.mp_id", r"ac_org\.name\s+like"],
    )
    bad_sql = (
        "SELECT a.cons_no AS 客户编号 FROM m_c_cons a "
        "JOIN ac_org o ON o.org_no = a.org_no "
        "JOIN m_c_meter m ON m.cons_no = a.cons_no "
        "WHERE ac_org.name LIKE '%城东%' AND m_c_meter.mp_id = '1'"
    )
    bad = E.judge(
        item, sql=bad_sql, tables=["m_c_cons", "ac_org", "m_c_meter"], exec_status="OK"
    )
    assert bad.forbid_hits == [r"m_c_meter\.mp_id", r"ac_org\.name\s+like"]
    assert bad.antipattern_ok is False
    assert bad.correct is False
    assert "反模式" in bad.failed_dimensions()

    # 大小写不敏感：SQL 大写、pattern 小写也算命中
    upper = "SELECT cons_no FROM m_c_cons WHERE AC_ORG.NAME LIKE '%x%'"
    upper_result = E.judge(
        _blind_item(
            expectColumns=[],
            expectOrgNos=[],
            expectJoinTables=[],
            expectFields=["cons_no"],
            mustContain=["cons_no"],
            forbidPatterns=[r"ac_org\.name\s+like"],
            expectTables=["m_c_cons"],
        ),
        sql=upper,
        tables=["m_c_cons"],
        exec_status="OK",
    )
    assert upper_result.forbid_hits == [r"ac_org\.name\s+like"]
    assert upper_result.antipattern_ok is False

    # 干净 SQL → 零触发
    clean = E.judge(
        item,
        sql="SELECT a.cons_no AS 客户编号 FROM m_c_cons a JOIN ac_org o ON o.id = a.org_no",
        tables=["m_c_cons", "ac_org"],
        exec_status="OK",
    )
    assert clean.forbid_hits == [] and clean.antipattern_ok is True
    assert clean.correct is True

    # 非法正则降级为子串匹配，不抛异常
    weird = E.judge(
        _blind_item(
            expectColumns=[],
            expectOrgNos=[],
            expectJoinTables=[],
            expectTables=[],
            expectFields=[],
            mustContain=[],
            forbidPatterns=["([unclosed"],
        ),
        sql="SELECT 1",
        tables=[],
        exec_status="OK",
    )
    assert weird.forbid_hits == [] and weird.antipattern_ok is True

    # 未配置 → 跳过
    assert E.judge(_legacy_item(), sql="SELECT 1", exec_status="OK").antipattern_ok is True


# ---------- 6. expectJoinTables ----------
def test_expect_join_tables_hit_and_missing():
    item = _blind_item(
        expectColumns=[],
        expectOrgNos=[],
        forbidPatterns=[],
        expectTables=["m_c_cons"],
        expectFields=["m_c_cons.cons_no"],
        mustContain=["cons_no"],
        expectJoinTables=["m_c_meter_mp_rela", "ac_org"],
    )
    missing = E.judge(
        item,
        sql="SELECT a.cons_no FROM m_c_cons a JOIN ac_org o ON o.id = a.org_no",
        tables=["m_c_cons", "ac_org"],
        exec_status="OK",
    )
    assert missing.join_hit is False
    assert missing.missing_join_tables == ["m_c_meter_mp_rela"]
    assert missing.correct is False
    assert "关联表" in missing.failed_dimensions()

    ok = E.judge(
        item,
        sql="SELECT a.cons_no FROM m_c_cons a JOIN ac_org o ON o.id = a.org_no "
        "JOIN m_c_meter_mp_rela r ON r.cons_no = a.cons_no",
        tables=["m_c_cons", "ac_org", "m_c_meter_mp_rela"],
        exec_status="OK",
    )
    assert ok.join_hit is True and ok.missing_join_tables == [] and ok.correct is True

    # 大小写不敏感
    upper = E.judge(
        _blind_item(
            expectColumns=[],
            expectOrgNos=[],
            forbidPatterns=[],
            expectTables=[],
            expectFields=[],
            mustContain=[],
            expectJoinTables=["M_C_METER_MP_RELA"],
        ),
        sql="SELECT 1",
        tables=["m_c_meter_mp_rela"],
        exec_status="OK",
    )
    assert upper.join_hit is True

    # 未配置 → 跳过
    assert E.judge(_legacy_item(), sql="SELECT 1", exec_status="OK").join_hit is True


# ---------- 7. NULL AS 占位 ----------
def test_null_placeholder_detection():
    assert E._has_null_placeholder("SELECT NULL AS 客户编号 FROM t") is True
    assert E._has_null_placeholder("SELECT a.id, NULL AS `供电单位` FROM t a") is True
    assert E._has_null_placeholder("SELECT a.id, NULL AS 供电单位 FROM t a") is True
    # 函数参数里的 NULL 不是占位
    assert E._has_null_placeholder("SELECT CAST(NULL AS CHAR) AS x FROM t") is False
    assert E._has_null_placeholder("SELECT CASE WHEN a = 1 THEN NULL ELSE a END AS x FROM t") is False
    assert E._has_null_placeholder("SELECT NULL FROM t") is False
    assert E._has_null_placeholder("") is False
    # 解析失败兜底正则
    assert E._has_null_placeholder("SELECT ??? NULL AS x") is True

    # 占位只统计、不判错（无其他期望时仍算通过）
    result = E.judge(
        _legacy_item(
            expectTables=[],
            expectFields=[],
            mustContain=[],
            expectColumns=[],
            expectOrgNos=[],
            forbidPatterns=[],
            expectJoinTables=[],
        ),
        sql="SELECT NULL AS 供电单位, a.id AS 编号 FROM m_c_cons a",
        tables=["m_c_cons"],
        exec_status="OK",
    )
    assert result.null_placeholder is True
    assert result.correct is True


# ---------- 8. 统计汇总 ----------
def test_group_stats_new_metrics_and_rates():
    """新指标分母 = 配置了对应字段的题目数；平均列覆盖按题平均。"""
    r1 = E.QuestionResult(
        id=1,
        question="q1",
        difficulty="EASY",
        exec_status="OK",
        executable=True,
        table_hit=True,
        field_hit=True,
        contain_hit=True,
        expect_columns=["客户编号", "客户名称"],
        column_hit=True,
        column_coverage=1.0,
        expect_org_nos=["5100150"],
        org_hit=True,
        forbid_patterns=[r"mp_id"],
        antipattern_ok=True,
        expect_join_tables=["m_c_meter_mp_rela"],
        join_hit=True,
        prompt_tokens=100,
        completion_tokens=10,
        elapsed_ms=1000,
        cost=0.001,
    )
    r2 = E.QuestionResult(
        id=2,
        question="q2",
        difficulty="HARD",
        exec_status="OK",
        executable=True,
        table_hit=True,
        field_hit=True,
        contain_hit=True,
        expect_columns=["客户编号", "客户名称"],
        column_hit=False,
        column_coverage=0.5,
        missing_columns=["客户名称"],
        expect_org_nos=["5100170"],
        org_hit=False,
        missing_org_nos=["5100170"],
        forbid_patterns=[r"m_c_meter\.mp_id"],
        forbid_hits=[r"m_c_meter\.mp_id"],
        antipattern_ok=False,
        expect_join_tables=["ac_org"],
        join_hit=False,
        missing_join_tables=["ac_org"],
        prompt_tokens=200,
        completion_tokens=20,
        elapsed_ms=3000,
        cost=0.002,
    )
    r3 = E.QuestionResult(
        id=3,
        question="q3",
        difficulty="MEDIUM",
        exec_status="SCHEMA_OK",
        executable=True,
        table_hit=True,
        field_hit=True,
        contain_hit=True,
        prompt_tokens=300,
        completion_tokens=30,
        elapsed_ms=2000,
        cost=0.003,
        null_placeholder=True,
        repair_rounds=1,
    )

    stats = E._group_stats([r1, r2, r3])
    # 旧指标口径不变
    assert stats["total"] == 3
    assert stats["first_pass"] == 1  # 仅 r1
    assert stats["correct"] == 2  # r1、r3
    assert stats["executable"] == 3
    assert stats["table_hit"] == 3 and stats["field_hit"] == 3 and stats["contain_hit"] == 3
    assert stats["prompt_tokens"] == 600 and stats["completion_tokens"] == 60
    assert stats["avg_elapsed_ms"] == 2000
    assert stats["avg_tokens"] == 220
    assert stats["avg_prompt_tokens"] == 200
    assert stats["total_cost"] == pytest.approx(0.006)

    # 新指标：分母只算配置了对应字段的题
    assert stats["column_expected"] == 2
    assert stats["column_hit"] == 1
    assert stats["column_coverage_rate"] == 50.0
    assert stats["column_avg_coverage"] == pytest.approx(75.0)  # (100% + 50%) / 2
    assert stats["org_expected"] == 2 and stats["org_hit"] == 1
    assert stats["org_filter_rate"] == 50.0
    assert stats["antipattern_expected"] == 2 and stats["antipattern_clean"] == 1
    assert stats["no_antipattern_rate"] == 50.0
    assert stats["join_expected"] == 2 and stats["join_hit"] == 1
    assert stats["join_table_hit_rate"] == 50.0
    assert stats["null_placeholder_count"] == 1
    # 新键为 additive，旧键齐全
    assert set(LEGACY_STATS_KEYS) <= set(stats)


def test_group_stats_legacy_dataset_has_no_new_metric_samples():
    """旧评测集（无新字段）：新指标全部无样本（None/0），旧指标数值不受影响。"""
    items = [
        _legacy_item(id=1, difficulty="EASY"),
        _legacy_item(
            id=2,
            difficulty="HARD",
            expectTables=["m_c_cons", "ac_org"],
        ),
    ]
    r1 = E.judge(
        items[0], sql="SELECT cons_no FROM m_c_cons", tables=["m_c_cons"], exec_status="OK"
    )
    r1.prompt_tokens, r1.completion_tokens, r1.elapsed_ms, r1.cost = 100, 10, 1000, 0.001
    r2 = E.judge(items[1], sql="SELECT cons_no FROM m_c_cons", tables=["m_c_cons"], exec_status="ERROR")
    r2.prompt_tokens, r2.completion_tokens, r2.elapsed_ms, r2.cost = 200, 20, 3000, 0.002

    stats = E._group_stats([r1, r2])
    assert stats["total"] == 2
    assert stats["first_pass"] == 1
    assert stats["correct"] == 1
    assert stats["executable"] == 1
    # r2 是执行失败（ERROR），但 SQL 文本仍命中了字段/片段；表期望 2 张只用到 1 张 → 表未命中
    assert stats["table_hit"] == 1
    assert stats["field_hit"] == 2
    assert stats["contain_hit"] == 2
    assert stats["avg_elapsed_ms"] == 2000
    assert stats["avg_tokens"] == 165
    assert stats["avg_prompt_tokens"] == 150
    assert stats["prompt_tokens"] == 300
    assert stats["completion_tokens"] == 30
    assert stats["total_cost"] == pytest.approx(0.003)
    # 新指标：未配置 → 无样本
    assert stats["column_expected"] == 0 and stats["column_coverage_rate"] is None
    assert stats["column_avg_coverage"] is None
    assert stats["org_expected"] == 0 and stats["org_filter_rate"] is None
    assert stats["antipattern_expected"] == 0 and stats["no_antipattern_rate"] is None
    assert stats["join_expected"] == 0 and stats["join_table_hit_rate"] is None
    assert stats["null_placeholder_count"] == 0


# ---------- 9. summary JSON ----------
def test_summary_json_carries_legacy_and_new_metrics():
    item = _blind_item(
        expectOrgNos=["5100150", "5100170"],  # SQL_PARTIAL 只有 5100150 → 缺 5100170
        expectJoinTables=["m_c_meter_mp_rela", "ac_org"],  # SQL_PARTIAL 实际表里两张都没有
    )
    result = E.judge(
        item, sql=SQL_PARTIAL, tables=["m_c_cons", "m_c_meter"], exec_status="SCHEMA_OK"
    )
    result.prompt_tokens, result.completion_tokens, result.elapsed_ms, result.cost = 500, 50, 1200, 0.01
    summary = E._summary_json([result], Path("eval-questions-epmp-blind.jsonl"), "blind-v1", mode_text="SCHEMA")

    assert summary["label"] == "blind-v1"
    assert summary["sourceFile"] == "eval-questions-epmp-blind.jsonl"
    assert summary["mode"] == "SCHEMA"
    overall = summary["overall"]
    assert overall["total"] == 1
    assert overall["column_expected"] == 1 and overall["column_hit"] == 0
    assert overall["column_coverage_rate"] == 0.0
    assert overall["column_avg_coverage"] == pytest.approx(66.7, abs=0.1)
    assert overall["org_filter_rate"] == 0.0
    assert overall["no_antipattern_rate"] == 0.0
    assert overall["join_table_hit_rate"] == 0.0
    assert overall["null_placeholder_count"] == 1
    assert overall["avg_prompt_tokens"] == 500
    assert set(LEGACY_STATS_KEYS) <= set(overall)
    assert set(summary["levels"]) == {"EASY", "MEDIUM", "HARD"}
    assert summary["levels"]["HARD"]["total"] == 1

    row = summary["results"][0]
    # 旧字段
    assert row["id"] == 101 and row["difficulty"] == "HARD"
    assert row["execStatus"] == "SCHEMA_OK" and row["repairRounds"] == 0
    assert row["sql"] == SQL_PARTIAL
    assert row["tables"] == ["m_c_cons", "m_c_meter"]
    assert row["firstPass"] is False and row["correct"] is False
    # 新字段
    assert row["category"] == "跨案例组合"
    assert row["outputColumns"] == ["客户编号", "客户名称", "表计编号", "供电单位"]
    assert row["columnHit"] is False
    assert row["columnCoverage"] == pytest.approx(2 / 3, abs=1e-3)
    assert row["missingColumns"] == ["应收电费"]
    assert row["orgHit"] is False and row["missingOrgNos"] == ["5100170"]
    assert row["antipatternOk"] is False and row["forbidHits"] == [r"m_c_meter\.mp_id"]
    assert row["joinHit"] is False
    assert row["missingJoinTables"] == ["m_c_meter_mp_rela", "ac_org"]
    assert row["nullPlaceholder"] is True
    # 可 JSON 序列化
    dumped = json.dumps(summary, ensure_ascii=False)
    assert "column_coverage_rate" in dumped and "expectColumns" not in dumped

    # 旧调用方式（3 个位置参数）仍可用
    legacy_summary = E._summary_json([result], Path("x.jsonl"), "v1")
    assert legacy_summary["mode"] is None
    assert legacy_summary["overall"]["column_expected"] == 1


# ---------- 10. 报告 ----------
def test_report_overview_and_new_metric_rows():
    blind_pass = E.judge(
        _blind_item(id=1),
        sql=SQL_FULL,
        tables=["m_c_cons", "ac_org"],
        exec_status="SCHEMA_OK",
    )
    blind_fail = E.judge(
        _blind_item(
            id=2,
            category="强口径陷阱",
            expectTables=["m_c_cons", "m_c_meter_mp_rela"],
            expectOrgNos=["5100150", "5100170"],
            expectJoinTables=["m_c_meter_mp_rela", "ac_org"],
        ),
        sql=SQL_PARTIAL,
        tables=["m_c_cons", "m_c_meter"],
        exec_status="SCHEMA_OK",
        repair_rounds=1,
    )
    blind_pass.prompt_tokens, blind_pass.completion_tokens, blind_pass.elapsed_ms = 1000, 100, 1500
    blind_fail.prompt_tokens, blind_fail.completion_tokens, blind_fail.elapsed_ms = 2000, 200, 2500

    mode_text = "沿用库当前档位（--keep-mode，ds_id=2）：SCHEMA"
    report = E.build_report([blind_pass, blind_fail], Path("eval-questions-epmp-blind.jsonl"), mode_text=mode_text)
    stats = E._group_stats([blind_pass, blind_fail])

    # 报告头与判定口径
    assert mode_text in report
    assert "SCHEMA_OK" in report
    assert "输出列完整率（column_coverage_rate）" in report
    assert "组织编号过滤命中率（org_filter_rate）" in report
    assert "反模式零触发率（no_antipattern_rate）" in report
    assert "NULL AS 占位题数（null_placeholder_count）" in report
    assert "平均 Prompt Tokens" in report
    assert "关联表命中率（expectJoinTables）" in report
    # §1 数值：输出列 1/2；平均列覆盖 = (100% + 66.7%) / 2，按实际统计值断言
    assert "50.0%（1/2 题）" in report
    assert f"平均列覆盖 {stats['column_avg_coverage']:.1f}%" in report
    assert "组织编号过滤命中率（org_filter_rate） | 50.0%（1/2 题）" in report
    assert "反模式零触发率（no_antipattern_rate） | 50.0%（1/2 题）" in report
    assert "NULL AS 占位题数（null_placeholder_count） | 1 题" in report
    assert "含 `NULL AS` 占位的题目：#2" in report
    # §3 新维度列 + 分类列
    assert "| # | 难度 | 分类 | 问题 | execStatus |" in report
    assert "| 输出列 | org | 反模式 | 关联表 |" in report
    assert "| 1 | HARD | 跨案例组合 |" in report
    assert "✅ 一次成功" in report and "❌ 未通过" in report
    # §4 失败维度明细
    assert "输出列缺失：`应收电费`" in report
    assert "组织编号缺失：`5100170`" in report
    assert "命中反模式：`m_c_meter\\.mp_id`" in report
    assert "缺少关联表：`m_c_meter_mp_rela`、`ac_org`" in report
    assert "缺少期望表：`m_c_meter_mp_rela`" in report
    assert "含 `NULL AS` 占位（不判错" in report
    # §5 调优建议
    assert "输出列缺列" in report
    assert "组织编号过滤未命中" in report
    assert "命中反模式" in report


def test_report_legacy_dataset_keeps_old_shape_and_shows_unconfigured():
    """旧评测集：§1 新指标显示"未配置"，§3 不追加新列，报告仍可生成。"""
    result = E.judge(
        _legacy_item(expectTables=["c_khxx"], expectFields=["c_khxx.khbh"], mustContain=["khbh"]),
        sql="SELECT khbh FROM c_khxx",
        tables=["c_khxx"],
        exec_status="OK",
    )
    report = E.build_report([result], Path("eval-questions-cases.jsonl"))
    assert E.AUTO_LOCK_MODE_TEXT in report
    assert "输出列完整率（column_coverage_rate） | -（本评测集未配置 expectColumns）" in report
    assert "组织编号过滤命中率（org_filter_rate） | -（本评测集未配置 expectOrgNos）" in report
    assert "反模式零触发率（no_antipattern_rate） | -（本评测集未配置 forbidPatterns）" in report
    assert "NULL AS 占位题数（null_placeholder_count） | 0 题" in report
    assert "平均 Prompt Tokens | 0 |" in report
    # §3 不追加新维度列
    assert "| # | 难度 | 问题 | execStatus | 修复轮数 | 表 | 字段 | 片段 | 自动判定 | 耗时(ms) | tokens |" in report
    assert "| 输出列 | org | 反模式 | 关联表 |" not in report
    assert "无，全部通过自动判定。" in report


def test_report_all_passed_shows_no_failure_section_entries():
    result = E.judge(
        _blind_item(id=7),
        sql=SQL_FULL,
        tables=["m_c_cons", "ac_org"],
        exec_status="SCHEMA_OK",
    )
    report = E.build_report([result], Path("blind.jsonl"))
    assert "无，全部通过自动判定。" in report
    assert "## 4. 未通过明细" in report


# ---------- 11. 对比表 ----------
def _legacy_baseline() -> dict:
    """旧版 summary JSON（M33 之前的结构：无新指标/新 results 字段）。"""
    return {
        "label": "旧基线",
        "generatedAt": "2026-12-11 12:00:00",
        "sourceFile": "eval-questions-cases.jsonl",
        "overall": {
            "total": 30,
            "first_pass": 27,
            "correct": 29,
            "executable": 29,
            "table_hit": 29,
            "field_hit": 28,
            "contain_hit": 29,
            "avg_elapsed_ms": 1500,
            "avg_tokens": 2000,
            "total_cost": 0.2,
            "prompt_tokens": 54000,
            "completion_tokens": 6000,
        },
        "levels": {},
        "results": [],
    }


def test_comparison_with_legacy_baseline_shows_dashes_for_new_metrics():
    baseline = _legacy_baseline()
    current = _summary_json_for_compare()
    current["sourceFile"] = baseline["sourceFile"]
    lines = E._comparison_section(baseline, current)
    text = "\n".join(lines)

    # 旧指标行齐全
    for name in ("一次成功率", "修复后成功率", "可执行率", "表命中率", "字段命中率", "片段命中率", "平均耗时", "平均 tokens", "成本合计"):
        assert f"| {name} |" in text
    # 旧基线没有新指标 → 显示 —，不报错
    assert "| 输出列完整率 | — | 100.0% | — |" in text
    assert "| 组织编号过滤命中率 | — | 100.0% | — |" in text
    assert "| 反模式零触发率 | — | 100.0% | — |" in text
    assert "| NULL AS 占位题数 | — | 0 | — |" in text
    # 平均 Prompt Tokens 可由旧基线的 prompt_tokens/total 推导
    assert "| 平均 Prompt Tokens | 1800 | 2000 | +200 |" in text
    assert "两版评测集文件不同" not in text

    # 完整报告里也带对比表
    report = E.build_report(
        _blind_results(),
        Path("eval-questions-cases.jsonl"),
        baseline=baseline,
        mode_text="AUTO（测试）",
    )
    assert "## 1.1 上一版 vs 本次对比" in report
    assert "| 输出列完整率 | — |" in report


def test_comparison_between_two_new_baselines_shows_deltas():
    baseline = _summary_json_for_compare(
        column_hit=0,
        org_hit=0,
        antipattern_clean=0,
        join_hit=0,
        null_count=1,
        prompt_tokens=1000,
    )
    baseline["label"] = "blind-baseline"
    current = _summary_json_for_compare()  # 全 100%
    current["label"] = "blind-upgraded"
    text = "\n".join(E._comparison_section(baseline, current))

    assert "| 输出列完整率 | 0.0% | 100.0% | +100.0 个百分点 |" in text
    assert "| 组织编号过滤命中率 | 0.0% | 100.0% | +100.0 个百分点 |" in text
    assert "| 反模式零触发率 | 0.0% | 100.0% | +100.0 个百分点 |" in text
    assert "| 关联表命中率 | 0.0% | 100.0% | +100.0 个百分点 |" in text
    assert "| 平均 Prompt Tokens | 1000 | 2000 | +1000 |" in text
    assert "| NULL AS 占位题数 | 1 | 0 | -1 |" in text


def test_comparison_with_two_legacy_baselines_has_no_new_rows():
    baseline = _legacy_baseline()
    current = {
        "label": "旧新版",
        "generatedAt": "2026-12-12 10:00:00",
        "sourceFile": baseline["sourceFile"],
        "overall": dict(baseline["overall"]),
    }
    text = "\n".join(E._comparison_section(baseline, current))
    assert "输出列完整率" not in text
    assert "反模式零触发率" not in text
    assert "NULL AS 占位题数" not in text
    # 平均 Prompt Tokens 可推导 → 仍展示
    assert "| 平均 Prompt Tokens | 1800 | 1800 | +0 |" in text


def _blind_results() -> list[E.QuestionResult]:
    """2 条盲测结果：1 通过 + 1 失败（用于报告/对比测试）。"""
    passed = E.judge(
        _blind_item(id=1),
        sql=SQL_FULL,
        tables=["m_c_cons", "ac_org"],
        exec_status="SCHEMA_OK",
    )
    failed = E.judge(
        _blind_item(id=2),
        sql=SQL_PARTIAL,
        tables=["m_c_cons", "m_c_meter"],
        exec_status="SCHEMA_OK",
    )
    passed.prompt_tokens, passed.completion_tokens, passed.elapsed_ms = 1500, 100, 1000
    failed.prompt_tokens, failed.completion_tokens, failed.elapsed_ms = 2500, 200, 2000
    return [passed, failed]


def _summary_json_for_compare(
    column_hit: int = 1,
    org_hit: int = 1,
    antipattern_clean: int = 1,
    join_hit: int = 1,
    null_count: int = 0,
    prompt_tokens: int = 2000,
) -> dict:
    """构造一条新格式 summary（1 题，便于断言对比数值）。"""
    result = E.QuestionResult(
        id=1,
        question="q",
        difficulty="HARD",
        exec_status="SCHEMA_OK",
        executable=True,
        table_hit=True,
        field_hit=True,
        contain_hit=True,
        expect_columns=["客户编号", "客户名称"],
        column_hit=bool(column_hit),
        column_coverage=1.0 if column_hit else 0.0,
        expect_org_nos=["5100150"],
        org_hit=bool(org_hit),
        forbid_patterns=[r"mp_id"],
        antipattern_ok=bool(antipattern_clean),
        expect_join_tables=["ac_org"],
        join_hit=bool(join_hit),
        null_placeholder=bool(null_count),
        prompt_tokens=prompt_tokens,
        completion_tokens=200,
        elapsed_ms=1000,
        cost=0.01,
    )
    return E._summary_json([result], Path("eval-questions-epmp-blind.jsonl"), "blind", mode_text="SCHEMA")


# ---------- 12. 参数解析 / 档位说明 ----------
def test_parser_supports_keep_mode_and_keeps_legacy_args():
    parser = E.build_parser()
    args = parser.parse_args(
        [
            "--file",
            "blind.jsonl",
            "--ds-id",
            "2",
            "--output",
            "out.md",
            "--limit",
            "5",
            "--difficulty",
            "HARD",
            "--operator",
            "op",
            "--save-json",
            "s.json",
            "--compare",
            "b.json",
            "--label",
            "v9",
            "--keep-mode",
        ]
    )
    assert args.file == "blind.jsonl"
    assert args.ds_id == 2
    assert args.output == "out.md"
    assert args.limit == 5
    assert args.difficulty == "HARD"
    assert args.operator == "op"
    assert args.save_json == "s.json"
    assert args.compare == "b.json"
    assert args.label == "v9"
    assert args.keep_mode is True

    # 不传参：旧默认值不变，--keep-mode 默认关闭（旧行为：锁定 AUTO）
    defaults = parser.parse_args([])
    assert defaults.file == str(E.DEFAULT_FILE)
    assert defaults.output == str(E.DEFAULT_OUTPUT)
    assert defaults.ds_id is None
    assert defaults.limit is None
    assert defaults.operator == "离线评测"
    assert defaults.keep_mode is False


def test_describe_mode_keep_mode_uses_library_mode(monkeypatch):
    # 默认：锁定 AUTO（旧行为）
    assert E._describe_mode(2, False) == E.AUTO_LOCK_MODE_TEXT
    assert "AUTO" in E._describe_mode(None, False)

    # --keep-mode：读库当前档位（这里用桩避免依赖 DB）
    monkeypatch.setattr(E.orchestrator, "_exec_mode", lambda ds_id=None: "SCHEMA")
    described = E._describe_mode(2, True)
    assert "沿用库当前档位" in described and "SCHEMA" in described and "ds_id=2" in described
    assert E._describe_mode(None, True).endswith("：SCHEMA")
    assert E._detect_mode(2) == "SCHEMA"

    # 读档位异常 → 回落 AUTO，不影响评测
    def _boom(ds_id=None):
        raise RuntimeError("db down")

    monkeypatch.setattr(E.orchestrator, "_exec_mode", _boom)
    assert E._detect_mode(2) == "AUTO"
    assert "AUTO" in E._describe_mode(2, True)


# ---------- 13. evaluate_one 事件流（mock orchestrator，不调 LLM） ----------
def test_evaluate_one_maps_schema_ok_and_new_fields(monkeypatch):
    message = {
        "sql": SQL_FULL,
        "tables": ["m_c_cons", "ac_org"],
        "execStatus": "SCHEMA_OK",
        "execError": None,
        "repairRounds": 0,
    }

    def fake_run(session_id, question, operator, persist=False, ds_id=None):
        assert ds_id == 2 and persist is False
        yield SimpleNamespace(event="stage", data={})
        yield SimpleNamespace(event="result", data={"message": message})

    monkeypatch.setattr(E.orchestrator, "run", fake_run)
    monkeypatch.setattr(E, "_last_log_id", lambda: 0)
    monkeypatch.setattr(E, "_collect_usage", lambda min_id: (1200, 130, 0.02))

    result = E.evaluate_one(_blind_item(), "评测员", ds_id=2)
    assert result.exec_status == "SCHEMA_OK"
    assert result.executable is True
    assert result.correct is True and result.first_pass is True
    assert result.column_hit is True and result.column_coverage == 1.0
    assert result.org_hit is True and result.antipattern_ok is True and result.join_hit is True
    assert result.prompt_tokens == 1200 and result.completion_tokens == 130
    assert result.cost == pytest.approx(0.02)
    assert result.elapsed_ms >= 0
    assert result.error is None


def test_evaluate_one_error_path_still_counts_missing_dimensions(monkeypatch):
    """生成失败（没有 result 消息）→ 期望的列/组织/关联表都算未命中，反模式未触发。"""

    def fake_run(session_id, question, operator, persist=False, ds_id=None):
        yield SimpleNamespace(event="error", data={"msg": "模型超时"})
        return

    monkeypatch.setattr(E.orchestrator, "run", fake_run)
    monkeypatch.setattr(E, "_last_log_id", lambda: 0)
    monkeypatch.setattr(E, "_collect_usage", lambda min_id: (0, 0, 0.0))

    result = E.evaluate_one(_blind_item(), "评测员", ds_id=2)
    assert result.exec_status is None
    assert result.error == "模型超时"
    assert result.executable is False
    assert result.correct is False
    assert result.output_columns == []
    assert result.column_hit is False and result.missing_columns == ["客户编号", "客户名称", "应收电费"]
    assert result.org_hit is False and result.missing_org_nos == ["5100150"]
    assert result.join_hit is False and result.missing_join_tables == ["ac_org"]
    assert result.antipattern_ok is True  # 没 SQL → 不算命中反模式
    assert result.null_placeholder is False
    # 统计时该题仍进新指标分母（未覆盖）
    stats = E._group_stats([result])
    assert stats["column_expected"] == 1 and stats["column_coverage_rate"] == 0.0
    assert stats["column_avg_coverage"] == 0.0
    assert stats["org_filter_rate"] == 0.0
    assert stats["no_antipattern_rate"] == 100.0  # 无 SQL 不可能命中反模式


# ---------- 14. 评测集加载兼容 ----------
def test_load_questions_old_and_new_fields(tmp_path):
    legacy_line = {
        "id": 1,
        "question": "旧题",
        "expectTables": ["c_khxx"],
        "expectFields": ["c_khxx.khbh"],
        "mustContain": ["khbh"],
        "difficulty": "EASY",
    }
    blind_line = {
        "id": 2,
        "question": "新题",
        "expectTables": ["m_c_cons"],
        "expectFields": ["m_c_cons.cons_no"],
        "mustContain": ["cons_no"],
        "expectColumns": ["客户编号"],
        "expectOrgNos": ["5100150"],
        "forbidPatterns": [r"m_c_meter\.mp_id"],
        "expectJoinTables": ["ac_org"],
        "difficulty": "HARD",
        "category": "跨案例组合",
        "note": "盲测",
    }
    path = tmp_path / "mix.jsonl"
    path.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in (legacy_line, blind_line)) + "\n\n",
        encoding="utf-8",
    )

    loaded = E.load_questions(path)
    assert [item["id"] for item in loaded] == [1, 2]
    # 旧题：无新字段也能加载；新字段读取时缺省为空
    assert "expectColumns" not in loaded[0]
    first = E.judge(loaded[0], sql="SELECT khbh FROM c_khxx", tables=["c_khxx"], exec_status="OK")
    assert first.correct is True and first.column_hit is True and first.column_coverage is None
    # 新题：新字段原样保留
    assert loaded[1]["expectColumns"] == ["客户编号"]
    assert loaded[1]["expectOrgNos"] == ["5100150"]
    assert loaded[1]["forbidPatterns"] == [r"m_c_meter\.mp_id"]
    assert loaded[1]["expectJoinTables"] == ["ac_org"]
    assert loaded[1]["category"] == "跨案例组合"

    assert len(E.load_questions(path, limit=1)) == 1
    assert [item["id"] for item in E.load_questions(path, difficulty="HARD")] == [2]
    with pytest.raises(SystemExit):
        E.load_questions(path, difficulty="NOPE")
    with pytest.raises(SystemExit):
        E.load_questions(tmp_path / "not-exists.jsonl")


def test_real_legacy_datasets_still_load_and_judge():
    """仓库里的旧评测集 100% 兼容：字段齐全、能加载、能判定（不调 LLM）。"""
    cases_path = SEED_DIR / "eval-questions-cases.jsonl"
    epmp_path = SEED_DIR / "eval-questions-epmp.jsonl"
    demo_path = SEED_DIR / "eval-questions.jsonl"
    if not (cases_path.exists() and epmp_path.exists() and demo_path.exists()):
        pytest.skip("本地旧评测集缺失，跳过真实数据兼容测试")

    cases = E.load_questions(cases_path)
    epmp = E.load_questions(epmp_path)
    demo = E.load_questions(demo_path)
    assert len(cases) == 30, "旧 30 题评测集不应被改动"
    assert len(epmp) >= 30
    assert len(demo) == 30
    for dataset in (cases, epmp, demo):
        for item in dataset:
            assert set(LEGACY_ITEM_KEYS) <= set(item), item
            assert isinstance(item["expectTables"], list)
            assert isinstance(item["expectFields"], list)
            assert isinstance(item["mustContain"], list)

    # 对旧题做判定：新字段缺省 → 新维度跳过；旧维度与旧辅助函数口径一致
    item = next(row for row in demo if row["expectTables"] and row["expectFields"])
    tables = list(item["expectTables"])
    fields = [field.split(".")[-1] for field in item["expectFields"]]
    sql = "SELECT " + ", ".join(fields) + " FROM " + ", ".join(tables)
    result = E.judge(item, sql=sql, tables=tables, exec_status="OK")
    actual_tables = {table.lower() for table in tables}
    assert result.executable is True
    assert result.table_hit == all(table.lower() in actual_tables for table in item["expectTables"])
    assert result.field_hit == E._field_hit(sql, item["expectFields"])
    assert result.contain_hit == E._contain_hit(sql, item["mustContain"])
    assert result.column_hit is True and result.column_coverage is None
    assert result.org_hit is True and result.antipattern_ok is True and result.join_hit is True
    assert not (
        result.expect_columns
        or result.expect_org_nos
        or result.forbid_patterns
        or result.expect_join_tables
    )
    # 旧题不会因为新指标被误判（correct 只取决于旧维度 + 可执行）
    assert result.correct == (
        result.executable and result.table_hit and result.field_hit and result.contain_hit
    )
