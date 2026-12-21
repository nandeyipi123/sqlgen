"""migrate_field_codes 单测：从真实 SQL 反推字段→code_type（不执行任何 SQL）。"""

import json
from pathlib import Path

import pytest

from app.tools import migrate_field_codes as m4

IMPORT_DIR = Path(__file__).resolve().parents[2] / "import" / "epmp"


# ---------------------------------------------------------------------------
# 证据解析：变体 + scope 隔离
# ---------------------------------------------------------------------------
def test_mine_basic_join_forms():
    sqls = [
        "select 1 from m_c_cons a left join m_p_code p1 on p1.code_type='elecTypeCode' and p1.value=a.elec_type_code",
        "SELECT 1 FROM m_c_cons a LEFT JOIN m_p_code p1 ON p1.code_type = 'elecTypeCode' AND p1.value = a.elec_type_code",
        "SELECT 1 FROM m_c_cons a LEFT JOIN m_p_code p1 ON p1.`code_type`='elecTypeCode' AND p1.`value`=a.`elec_type_code`",
        "SELECT 1 FROM m_c_cons a LEFT JOIN m_p_code p1 ON p1.value=a.elec_type_code AND p1.code_type='elecTypeCode'",
        "SELECT 1 FROM m_c_cons a LEFT JOIN m_p_code p1 ON p1.code_type='elecTypeCode' AND a.elec_type_code=p1.value",
    ]
    for sql in sqls:
        evidence = m4.mine_sql_evidence(sql, "x.sql:1")
        assert len(evidence) == 1, sql
        assert evidence[0]["tableName"] == "m_c_cons"
        assert evidence[0]["columnName"] == "elec_type_code"
        assert evidence[0]["codeType"] == "elecTypeCode"


def test_mine_subquery_unaliased_pcode():
    """子查询里 m_p_code 无别名时，也要能通过外层别名反查表。"""
    sql = (
        "SELECT (SELECT name FROM m_p_code WHERE code_type='mpSortCode' AND value=mp.type_code LIMIT 1) z "
        "FROM m_c_mp mp"
    )
    evidence = m4.mine_sql_evidence(sql, "x.sql:1")
    assert [(e["tableName"], e["columnName"], e["codeType"]) for e in evidence] == [
        ("m_c_mp", "type_code", "mpSortCode")
    ]


def test_mine_scope_isolation_same_alias_p1():
    """两个子查询都用 p1 别名指向不同 code_type，不能串味。"""
    sql = (
        "SELECT "
        "(SELECT name FROM m_p_code p1 WHERE p1.code_type='mpSortCode' AND p1.value=mp.type_code LIMIT 1) a, "
        "(SELECT name FROM m_p_code p1 WHERE p1.code_type='mpStatus' AND p1.value=mp.status_code LIMIT 1) b "
        "FROM m_c_mp mp"
    )
    evidence = m4.mine_sql_evidence(sql, "x.sql:1")
    mapping = {(e["columnName"], e["codeType"]) for e in evidence}
    assert ("type_code", "mpSortCode") in mapping
    assert ("status_code", "mpStatus") in mapping
    assert len(mapping) == 2


def test_mine_unresolvable_alias_skipped():
    sql = "SELECT 1 FROM m_c_cons a JOIN m_p_code p1 ON p1.code_type='statusCode' AND p1.value=x.status_code"
    assert m4.mine_sql_evidence(sql, "x.sql:1") == []


# ---------------------------------------------------------------------------
# 聚合 / 推断 / 覆盖率
# ---------------------------------------------------------------------------
def _code_payload():
    return {
        "codes": [
            {"codeType": "elecTypeCode", "value": "100", "name": "大工业用电"},
            {"codeType": "psVoltCode", "value": "AC00101", "name": "交流10kV"},
            {"codeType": "noteTypeCode", "value": "01", "name": "发票"},
            {"codeType": "statusCode", "value": "0", "name": "正常"},
        ]
    }


def _enum_row(table, column, is_enum=1, comment="说明"):
    return {
        "table_name": table,
        "column_name": column,
        "is_enum": is_enum,
        "business_name": comment,
        "column_comment": comment,
    }


def _fixture_evidence():
    return [
        {"tableName": "m_c_cons", "columnName": "elec_type_code", "codeType": "elecTypeCode", "loc": "a.sql:1"},
        {"tableName": "m_c_cons", "columnName": "elec_type_code", "codeType": "elecTypeCode", "loc": "b.sql:2"},
        {"tableName": "m_c_cons", "columnName": "volt_code", "codeType": "psVoltCode", "loc": "a.sql:1"},
        {"tableName": "m_c_cons", "columnName": "note_type_code", "codeType": "noteTypeCode", "loc": "a.sql:1"},
        {"tableName": "m_c_inv", "columnName": "note_type_code", "codeType": "noteTypeCode", "loc": "a.sql:1"},
        {"tableName": "m_a_inv", "columnName": "note_use_state", "codeType": "noteTypeCode", "loc": "c.sql:3"},
    ]


def test_build_field_map_coverage_inference_and_enable():
    all_rows = [
        _enum_row("m_c_cons", "elec_type_code"),
        _enum_row("m_c_cons", "volt_code"),
        _enum_row("m_a_inv", "note_type_code"),      # 同名列推断
        _enum_row("m_a_pay_flow", "status_code"),    # 驼峰回退
        _enum_row("m_x", "unknown_code"),            # 完全补不上
        _enum_row("m_a_inv", "note_use_state", is_enum=0),  # SQL 证据但当前未标
    ]
    field_map = m4.build_field_map(_fixture_evidence(), _code_payload(), [r for r in all_rows if r["is_enum"]], all_rows)
    exact = field_map["exact"]
    inferred = field_map["inferred"]
    assert exact[("m_c_cons", "elec_type_code")]["evidenceCount"] == 2
    assert exact[("m_a_inv", "note_use_state")]["codeType"] == "noteTypeCode"
    assert inferred[("m_a_inv", "note_type_code")]["codeType"] == "noteTypeCode"
    # 显式覆盖 = 有直接证据的 is_enum 字段 + 推断字段
    covered = field_map["explicitCovered"]
    assert ("m_c_cons", "elec_type_code") in covered
    assert ("m_c_cons", "volt_code") in covered
    assert ("m_a_inv", "note_type_code") in covered
    # 驼峰回退
    assert ("m_a_pay_flow", "status_code") in field_map["fallbackCovered"]
    # 完全补不上
    assert ("m_x", "unknown_code") in field_map["unmappedHard"]
    # 补开 is_enum
    assert field_map["enableEnum"] == [("m_a_inv", "note_use_state")]


def test_build_field_map_case_normalized_and_excluded_type():
    payload = _code_payload()
    all_rows = [_enum_row("m_c_cons", "ctl_mode")]
    evidence = [
        {"tableName": "m_c_cons", "columnName": "ctl_mode", "codeType": "ctlmode", "loc": "a.sql:1"},
    ]
    # codes 里没有 ctlMode → 该证据被排除
    field_map = m4.build_field_map(evidence, payload, all_rows, all_rows)
    assert field_map["exact"] == {}
    assert "ctlmode" in "".join(field_map["excludedTypes"])

    payload["codes"].append({"codeType": "ctlMode", "value": "01", "name": "本地费控"})
    field_map = m4.build_field_map(evidence, payload, all_rows, all_rows)
    assert field_map["exact"][("m_c_cons", "ctl_mode")]["codeType"] == "ctlMode"
    assert ("ctlmode", "ctlMode") in field_map["caseVariants"]


def test_build_field_map_conflict_kept():
    payload = _code_payload()
    payload["codes"].append({"codeType": "statusCode", "value": "0", "name": "正常"})
    all_rows = [_enum_row("m_c_cons", "volt_code")]
    evidence = [
        {"tableName": "m_c_cons", "columnName": "volt_code", "codeType": "psVoltCode", "loc": "a.sql:1"},
        {"tableName": "m_c_cons", "columnName": "volt_code", "codeType": "psVoltCode", "loc": "b.sql:1"},
        {"tableName": "m_c_cons", "columnName": "volt_code", "codeType": "statusCode", "loc": "c.sql:1"},
    ]
    field_map = m4.build_field_map(evidence, payload, all_rows, all_rows)
    assert field_map["conflicts"]
    # 保留证据多的类型
    assert field_map["exact"][("m_c_cons", "volt_code")]["codeType"] == "psVoltCode"


# ---------------------------------------------------------------------------
# JSON / SQL
# ---------------------------------------------------------------------------
def _fixture_field_map():
    all_rows = [
        _enum_row("m_c_cons", "elec_type_code"),
        _enum_row("m_c_cons", "volt_code"),
        _enum_row("m_a_inv", "note_type_code"),
        _enum_row("m_a_pay_flow", "status_code"),
        _enum_row("m_x", "unknown_code"),
        _enum_row("m_a_inv", "note_use_state", is_enum=0),
    ]
    return m4.build_field_map(
        _fixture_evidence(), _code_payload(), [r for r in all_rows if r["is_enum"]], all_rows
    )


def test_build_json_payload_shape():
    field_map = _fixture_field_map()
    payload = m4.build_json_payload(field_map, _fixture_evidence(), {"units": []})
    assert payload["summary"]["enumFieldCount"] == 5
    assert payload["summary"]["baselineCamelMapped"] >= 1
    assert payload["summary"]["explicitCoveredEnumFields"] == 3
    assert len(payload["mappings"]) >= 4
    for item in payload["mappings"]:
        assert item["confidence"] in ("HIGH", "MEDIUM")
        assert item["method"] in ("JOIN", "COLUMN_NAME")
        if item["method"] == "COLUMN_NAME":
            assert item["inferred"] is True
            assert item["inferredFrom"]
    assert payload["enableEnumFields"][0]["columnName"] == "note_use_state"
    assert any(item["tableName"] == "m_x" for item in payload["unmapped"])


def test_build_sql_is_safe_and_idempotent():
    field_map = _fixture_field_map()
    sql = m4.build_sql(field_map)
    assert m4.validate_sql(sql) == []
    assert sql.count("UPDATE `t_column_dict`") == len(field_map["exact"]) + len(field_map["inferred"])
    assert "`ds_id` = 2" in sql
    assert "ds_id` = 1" not in sql
    assert "code_type_source` = 'SQL'" in sql
    assert "code_type_source` = 'SQL_NAME'" in sql
    assert "code_type_source` = 'SQL_ENABLE'" in sql
    assert "DELETE" not in sql and "INSERT" not in sql
    # 幂等：只差生成时间
    sql2 = m4.build_sql(field_map)
    strip = lambda text: "\n".join(
        line for line in text.splitlines() if not line.startswith("-- 生成时间")
    )
    assert strip(sql) == strip(sql2)


def test_validate_sql_rejects_demo_and_non_update():
    assert any("ds_id=1" in error for error in m4.validate_sql("UPDATE t_column_dict SET code_type='x' WHERE ds_id=1;"))
    assert any("写操作" in error for error in m4.validate_sql("DELETE FROM t_column_dict WHERE ds_id=2;"))
    assert any("t_column_dict" in error for error in m4.validate_sql("UPDATE t_datasource SET name='x' WHERE id=2;"))


def test_code_type_candidates_matches_backend_rule():
    assert "elecTypeCode" in m4.code_type_candidates("elec_type_code")
    assert "statusCode" in m4.code_type_candidates("status_code")
    assert m4.code_type_candidates("volt_code") == ["volt_code", "volt", "voltCode"]
    assert m4.code_type_candidates("mp_no") == []


# ---------------------------------------------------------------------------
# 真实产物集成自检（需要 M1 产物 + 本地 sqlgen）
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not (IMPORT_DIR / "sql-candidates.json").exists(), reason="M1 产物不存在")
def test_real_reference_evidence_counts():
    payload = json.loads((IMPORT_DIR / "sql-candidates.json").read_text(encoding="utf-8"))
    evidence = m4.collect_evidence(payload)
    by_field = {}
    column_total = {}
    for item in evidence:
        key = (item["tableName"], item["columnName"], item["codeType"])
        by_field[key] = by_field.get(key, 0) + 1
        column_total[item["columnName"]] = column_total.get(item["columnName"], 0) + 1
    # Lead 示例：elec_type_code 全 SQL 22 次；落到 m_c_cons 上 13 次
    assert column_total["elec_type_code"] == 22
    assert by_field[("m_c_cons", "elec_type_code", "elecTypeCode")] == 13
    assert by_field[("m_c_cons", "status_code", "statusCode")] >= 5


@pytest.mark.skipif(not (IMPORT_DIR / "sql-candidates.json").exists(), reason="M1 产物不存在")
def test_generate_dry_run_real():
    """真实产物 self-check：校验生成器与「当前知识库」一致，不写死具体数字。

    知识库是持续维护的：补一批映射就会从 166 个枚举字段涨到 173 个，
    写死 166/134/47 这类数字每轮都要改，且信号很弱。这里断言的是不变量：
    字段数取自库、三分类之和等于总数、已映射数与库里 code_type 非空数一致、
    覆盖率达标、无冲突、selfCheck 无错误。
    """
    from sqlalchemy import text

    from app.core.db import PlatformSession

    try:
        manifest = m4.generate(dry_run=True)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"本地 sqlgen / epmp 知识库不可用：{exc}")
    summary = manifest["summary"]

    with PlatformSession() as db:
        db_enum = db.execute(
            text("SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND is_enum=1")
        ).scalar_one()
        db_mapped = db.execute(
            text(
                "SELECT COUNT(*) FROM t_column_dict "
                "WHERE ds_id=2 AND is_enum=1 AND code_type IS NOT NULL"
            )
        ).scalar_one()

    # 1) 枚举字段总数必须与库一致（生成器读的就是这个库）
    assert summary["enumFieldCount"] == int(db_enum)
    # 2) 三类之和等于总数：不能有字段被漏统计
    assert (
        summary["explicitCoveredEnumFields"]
        + summary["fallbackCoveredEnumFields"]
        + summary["hardUnmappedEnumFields"]
        == summary["enumFieldCount"]
    )
    # 3) 已映射字段数 = 库里 code_type 非空的枚举字段数
    assert summary["explicitCoveredEnumFields"] == int(db_mapped)
    # 4) M4 目标：显式覆盖率 ≥70%（当前 141/173 = 81.5%）
    assert summary["explicitCoveredRate"] >= 0.7
    assert summary["effectiveCoveredEnumFields"] == (
        summary["explicitCoveredEnumFields"] + summary["fallbackCoveredEnumFields"]
    )
    # 5) 无冲突、selfCheck 无错误
    assert summary["conflictCount"] == 0
    assert manifest["selfCheck"]["errors"] == []
