"""SQL 硬校验测试（≥12 个用例）。

大部分用显式白名单，保证测试不依赖库里的知识库数据；
最后两个用真实知识库，验证"待审字段不进入白名单"。
"""

from app.services import sql_guard
from app.services.schema_context import schema_context

# 测试用的固定白名单（不依赖数据库）
WHITELIST = {
    "c_khxx": {"khbh", "khmc", "gds", "yhlx", "khzt", "lxdh", "dz", "lrrq", "bz"},
    "c_ysdf": {"id", "khbh", "yhbh", "ym", "ysje", "sjje", "qfje", "yjje"},
    "c_tq": {"tqbh", "tqmc", "gds"},
}


def guard(sql: str):
    return sql_guard.check(sql, whitelist=WHITELIST)


def test_valid_select_passes():
    result = guard("SELECT a.khbh, a.khmc FROM c_khxx a WHERE a.gds = 'YC'")
    assert result.ok is True
    assert result.verified is True
    assert result.tables == ["c_khxx"]


def test_non_select_is_rejected():
    result = guard("UPDATE c_khxx SET khmc = 'x'")
    assert result.ok is False
    assert any("SELECT" in error for error in result.errors)


def test_dangerous_keyword_is_rejected():
    result = guard("SELECT SLEEP(10) FROM c_khxx")
    assert result.ok is False
    assert any("SLEEP" in error for error in result.errors)


def test_multiple_statements_are_rejected():
    result = guard("SELECT 1; SELECT 2")
    assert result.ok is False
    assert any("单条" in error for error in result.errors)


def test_delete_after_select_is_rejected():
    result = guard("SELECT khbh FROM c_khxx; DELETE FROM c_khxx")
    assert result.ok is False


def test_hallucinated_column_is_rejected():
    result = guard("SELECT a.dfje FROM c_ysdf a")
    assert result.ok is False
    assert any("dfje" in error for error in result.errors)
    # 错误信息里要带可用字段，方便回灌给模型修复
    assert any("qfje" in error for error in result.errors)


def test_hallucinated_table_is_rejected():
    result = guard("SELECT khbh FROM c_not_exist")
    assert result.ok is False
    assert any("c_not_exist" in error for error in result.errors)


def test_trailing_semicolon_is_allowed():
    result = guard("SELECT khbh FROM c_khxx;")
    assert result.ok is True


def test_case_insensitive():
    result = guard("select A.KHBH from C_KHXX A")
    assert result.ok is True


def test_subquery_with_alias():
    result = guard("SELECT t.khbh FROM (SELECT khbh FROM c_khxx) t")
    assert result.ok is True


def test_join_with_aliases():
    result = guard(
        "SELECT k.khmc, y.qfje FROM c_khxx k JOIN c_ysdf y ON k.khbh = y.khbh"
    )
    assert result.ok is True


def test_cte_is_rejected_for_mysql57():
    """目标库是 MySQL 5.7：CTE（WITH）必须被拒绝（生产库实测语法错误）。"""
    result = guard("WITH t AS (SELECT khbh, khmc FROM c_khxx) SELECT t.khmc FROM t")
    assert result.ok is False
    assert any("5.7" in error or "CTE" in error for error in result.errors)


def test_window_function_is_rejected_for_mysql57():
    """目标库是 MySQL 5.7：窗口函数（OVER()）必须被拒绝。"""
    result = guard(
        "SELECT khbh, ROW_NUMBER() OVER (ORDER BY khbh) AS rn FROM c_khxx"
    )
    assert result.ok is False
    assert any("窗口函数" in error or "OVER" in error for error in result.errors)


def test_derived_table_is_allowed_for_mysql57():
    """CTE 的替代写法（派生表）必须放行。"""
    result = guard(
        "SELECT t.khmc FROM (SELECT khbh, khmc FROM c_khxx) t"
    )
    assert result.ok is True


def test_comments_are_ignored():
    sql = "-- 这里写注释 DELETE 不算关键字\nSELECT khbh FROM c_khxx /* 块注释 */"
    result = guard(sql)
    assert result.ok is True
    assert result.tables == ["c_khxx"]


def test_keyword_inside_string_literal_is_ignored():
    result = guard("SELECT khbh FROM c_khxx WHERE bz = 'DELETE'")
    assert result.ok is True


def test_output_alias_in_order_by_is_allowed():
    result = guard("SELECT a.khmc AS 客户名称 FROM c_khxx a ORDER BY 客户名称")
    assert result.ok is True


def test_parse_failure_falls_back_to_regex():
    """语法不完整导致 sqlglot 解析失败 → 降级正则放行，标记 verified=False。"""
    result = guard("SELECT a.khbh FROM c_khxx a WHERE")
    assert result.ok is True
    assert result.parse_ok is False
    assert result.verified is False
    assert any("降级" in warning for warning in result.warnings)


def test_degraded_mode_still_catches_hallucination():
    result = guard("SELECT a.dfje FROM c_ysdf a WHERE")
    assert result.ok is False
    assert result.parse_ok is False
    assert any("dfje" in error for error in result.errors)


# ---------- 真实知识库 ----------
def test_reviewed_columns_are_in_whitelist(knowledge_ready):
    whitelist = schema_context.get_whitelist()
    assert "khbh" in whitelist["c_khxx"]
    assert "qfje" in whitelist["c_ysdf"]


def test_unreviewed_columns_are_rejected(knowledge_ready):
    """待审字段不能通过校验（从库里动态取一个待审字段，不依赖固定演示态）。"""
    from sqlalchemy import select

    from app.core.db import PlatformSession
    from app.models import ColumnDict

    with PlatformSession() as db:
        row = db.scalars(
            select(ColumnDict).where(ColumnDict.review_status == 0).limit(1)
        ).first()
    if row is None:
        import pytest

        pytest.skip("当前没有待审字段可测")

    result = sql_guard.check(f"SELECT {row.column_name} FROM {row.table_name}")
    assert result.ok is False
    assert any(row.column_name in error for error in result.errors)


# ---------- O9：后置语义守卫 ----------
O9_WHITELIST = {
    "m_c_cons": {"id", "cons_no", "cons_name", "org_no"},
}
O9_QUESTION = "请查询组织编号 5100102 下所有用户，包括列：用户编号、用户名称"


def test_strict_guard_missing_requested_column():
    sql = "SELECT cons_no AS 用户编号 FROM m_c_cons WHERE org_no LIKE '5100102%' LIMIT 5"
    result = sql_guard.check(
        sql,
        whitelist=O9_WHITELIST,
        question=O9_QUESTION,
        requested_columns=["用户编号", "用户名称"],
        strict_standard=True,
        ds_id=2,
    )
    assert result.ok is False
    assert any("缺少用户要求的输出列：用户名称" in error for error in result.errors)


def test_strict_guard_missing_org_filter():
    sql = "SELECT cons_no AS 用户编号, cons_name AS 用户名称 FROM m_c_cons WHERE org_no = '5100101' LIMIT 5"
    result = sql_guard.check(
        sql,
        whitelist=O9_WHITELIST,
        question=O9_QUESTION,
        requested_columns=["用户编号", "用户名称"],
        strict_standard=True,
        ds_id=2,
    )
    assert result.ok is False
    assert any("缺少用户指定的组织编号过滤条件" in error for error in result.errors)


def test_strict_guard_case_org_no_escalates_to_error():
    cases = " ".join(
        f"WHEN '{5100100 + i}' THEN '单位{i}'" for i in range(1, 6)
    )
    sql = (
        f"SELECT CASE org_no {cases} ELSE '其他' END AS 单位, cons_no AS 用户编号, "
        "cons_name AS 用户名称 FROM m_c_cons WHERE org_no LIKE '5100102%' LIMIT 5"
    )
    strict = sql_guard.check(
        sql,
        whitelist=O9_WHITELIST,
        question=O9_QUESTION,
        requested_columns=["用户编号", "用户名称"],
        strict_standard=True,
        ds_id=2,
    )
    assert strict.ok is False
    assert any("CASE WHEN 硬编码字典" in error for error in strict.errors)

    normal = sql_guard.check(
        sql,
        whitelist=O9_WHITELIST,
        question=O9_QUESTION,
        requested_columns=["用户编号", "用户名称"],
        strict_standard=False,
    )
    assert normal.ok is True
    assert any("CASE WHEN 硬编码字典" in warning for warning in normal.warnings)


def test_guard_null_as_warns_without_blocking():
    sql = (
        "SELECT cons_no AS 用户编号, cons_name AS 用户名称, NULL AS 电价名称 "
        "FROM m_c_cons WHERE org_no LIKE '5100102%' LIMIT 5"
    )
    result = sql_guard.check(
        sql,
        whitelist=O9_WHITELIST,
        question=O9_QUESTION + "、电价名称",
        requested_columns=["用户编号", "用户名称", "电价名称"],
        strict_standard=True,
        ds_id=2,
    )
    assert result.ok is True
    assert result.null_columns == ["电价名称"]
    assert any("NULL 占位" in warning for warning in result.warnings)


def test_non_strict_guard_does_not_trigger_semantic_errors():
    sql = "SELECT cons_no AS 用户编号 FROM m_c_cons WHERE org_no = '5100101' LIMIT 5"
    result = sql_guard.check(
        sql,
        whitelist=O9_WHITELIST,
        question=O9_QUESTION,
        requested_columns=["用户编号", "用户名称"],
        strict_standard=False,
    )
    assert result.ok is True
    assert not any("缺少用户要求的输出列" in error for error in result.errors)
    assert not any("组织编号" in error for error in result.errors)


def test_semantic_guard_switch_off_disables_checks(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "semantic_guard_enabled", False)
    sql = "SELECT cons_no FROM m_c_cons WHERE org_no = '5100101' LIMIT 5"
    result = sql_guard.check(
        sql,
        whitelist=O9_WHITELIST,
        question=O9_QUESTION,
        requested_columns=["用户编号", "用户名称"],
        strict_standard=True,
        ds_id=2,
    )
    assert result.ok is True
    assert result.null_columns == []


def test_parallel_subqueries_reusing_same_alias_do_not_collide():
    """两个并行子查询都用别名 a 指向不同表，不应互相覆盖误报字段不存在。"""
    wl = {
        "m_e_cons_prc_amt_arc": {"calc_id", "ym", "t_settle_pq", "t_amt", "org_no"},
        "m_e_cons_snap_arc": {"id", "cons_no"},
        "m_a_rcvbl_flow": {"id", "cons_no", "rcvbl_ym", "rcvbl_amt", "rcved_amt", "org_no", "settle_flag"},
        "m_a_rcvbl_flow_arc": {"id"},
    }
    sql = (
        "SELECT e.cons_no, e.ym, e.pq, e.amt, d.owe "
        "FROM ("
        "  SELECT s.cons_no, a.ym, SUM(a.t_settle_pq) AS pq, SUM(a.t_amt) AS amt "
        "  FROM m_e_cons_prc_amt_arc a "
        "  JOIN m_e_cons_snap_arc s ON s.id = a.calc_id "
        "  WHERE a.org_no LIKE '5100121%' "
        "  GROUP BY s.cons_no, a.ym"
        ") e "
        "LEFT JOIN ("
        "  SELECT a.cons_no, a.rcvbl_ym AS ym, SUM(a.rcvbl_amt - a.rcved_amt) AS owe "
        "  FROM m_a_rcvbl_flow a "
        "  WHERE a.org_no LIKE '5100121%' "
        "    AND NOT EXISTS (SELECT 1 FROM m_a_rcvbl_flow_arc b WHERE b.id = a.id) "
        "  GROUP BY a.cons_no, a.rcvbl_ym"
        ") d ON d.cons_no = e.cons_no AND d.ym = e.ym"
    )
    ok_res = sql_guard.check(sql, whitelist=wl)
    assert ok_res.ok is True, f"不应误报：{ok_res.errors}"

    # 反向校验：第二个子查询里真的写错字段时，仍必须精准报错
    bad_sql = sql.replace("a.rcvbl_amt", "a.bad_col_xyz")
    bad_res = sql_guard.check(bad_sql, whitelist=wl)
    assert bad_res.ok is False
    assert any("m_a_rcvbl_flow.bad_col_xyz" in err for err in bad_res.errors)
