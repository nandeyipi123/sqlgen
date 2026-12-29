"""M20：SQL 展示格式化（sqlPretty）测试。"""

from datetime import datetime
from types import SimpleNamespace

import sqlglot

from app.api.chat import _message_to_dict
from app.services.orchestrator import _build_result_message
from app.services.sql_format import pretty_sql


SINGLE_LINE = "SELECT a, b FROM t WHERE x = 1 AND y = 2 ORDER BY a LIMIT 10"


def test_pretty_single_line_has_line_breaks():
    pretty = pretty_sql(SINGLE_LINE)
    assert "\n" in pretty
    lines = [line.strip() for line in pretty.splitlines()]
    assert lines[0].startswith("SELECT")
    for keyword in ("FROM", "WHERE", "ORDER BY", "LIMIT"):
        assert any(line.startswith(keyword) for line in lines), keyword


def test_pretty_semantics_unchanged():
    pretty = pretty_sql(SINGLE_LINE)
    original_tree = sqlglot.parse_one(SINGLE_LINE, dialect="mysql")
    pretty_tree = sqlglot.parse_one(pretty, dialect="mysql")
    assert original_tree.sql(dialect="mysql") == pretty_tree.sql(dialect="mysql")


def test_pretty_keeps_chinese_alias_and_comment():
    sql = "SELECT org_no AS 组织编号, cons_name AS 用户名称 FROM m_c_cons WHERE org_no LIKE '5100150%'"
    pretty = pretty_sql(sql)
    assert "组织编号" in pretty and "用户名称" in pretty
    assert "'5100150%'" in pretty

    commented = "-- 中文注释\nSELECT 1 AS 一"
    pretty_commented = pretty_sql(commented)
    assert "中文注释" in pretty_commented
    assert "一" in pretty_commented


def test_pretty_keeps_literals_and_backticks():
    sql = "SELECT cons_no, cons_name FROM `m_c_cons` WHERE cons_name LIKE '%永安%'"
    pretty = pretty_sql(sql)
    assert "`m_c_cons`" in pretty
    assert "'%永安%'" in pretty
    # 语义等价
    assert sqlglot.parse_one(sql, dialect="mysql").sql(dialect="mysql") == sqlglot.parse_one(
        pretty, dialect="mysql"
    ).sql(dialect="mysql")


def test_pretty_invalid_sql_returns_original():
    bad = "SELECT ((( "
    assert pretty_sql(bad) == bad


def test_pretty_empty_returns_empty():
    assert pretty_sql("") == ""
    assert pretty_sql("   ") == ""


def test_pretty_cache_works():
    pretty_sql.cache_clear()
    first = pretty_sql(SINGLE_LINE)
    second = pretty_sql(SINGLE_LINE)
    assert first == second
    info = pretty_sql.cache_info()
    assert info.maxsize == 1024
    assert info.hits >= 1


def test_result_and_history_messages_have_sql_pretty():
    state = {
        "ds_id": 2,
        "sql": SINGLE_LINE,
        "explain": "",
        "assumptions": [],
        "tables": ["t"],
        "confidence": 0.9,
        "exec_status": "OK",
        "exec_error": None,
        "row_count": 1,
        "row_count_capped": False,
        "columns": ["a"],
        "rows": [[1]],
        "repair_rounds": 0,
    }
    message = _build_result_message(1, "测试问题", state, 10, datetime(2026, 11, 20, 10, 0, 0))
    assert message["sql"] == SINGLE_LINE
    assert message["sqlPretty"] == pretty_sql(SINGLE_LINE)
    assert "\n" in message["sqlPretty"]

    chat_message = SimpleNamespace(
        id=2,
        role="ASSISTANT",
        question="测试问题",
        created_at=datetime(2026, 11, 20, 10, 0, 0),
        sql_text=SINGLE_LINE,
        explain="",
        assumptions=[],
        tables_used=["t"],
        confidence=None,
        exec_status="OK",
        exec_error=None,
        row_count=1,
        columns_json=["a"],
        rows_preview=[[1]],
        repair_rounds=0,
        elapsed_ms=10,
    )
    history = _message_to_dict(chat_message)
    assert history["sql"] == SINGLE_LINE
    assert history["sqlPretty"] == pretty_sql(SINGLE_LINE)
    assert "\n" in history["sqlPretty"]

    # USER 消息不带 sqlPretty
    user_message = SimpleNamespace(
        id=3,
        role="USER",
        question="测试问题",
        created_at=datetime(2026, 11, 20, 10, 0, 0),
    )
    assert "sqlPretty" not in _message_to_dict(user_message)


def test_pretty_dba_style_keeps_ifnull_drops_table_as_and_breaks_where_and():
    sql = (
        "SELECT o.name AS 供电单位, IFNULL(a.amt, 0) AS 金额, COALESCE(a.x, a.y, 0) AS 兜底 "
        "FROM m_c_cons a LEFT JOIN ac_org o ON o.id = a.org_no "
        "WHERE a.org_no LIKE '5100121%' AND a.status_code <> '9' AND a.volt_code = 'AC00101'"
    )
    pretty = pretty_sql(sql)
    # 2 参数保留 IFNULL，3 参数保留 COALESCE
    assert "IFNULL(a.amt, 0) AS 金额" in pretty
    assert "COALESCE(a.x, a.y, 0) AS 兜底" in pretty
    # 表别名去掉冗余 AS，列别名保留 AS
    assert "FROM m_c_cons a" in pretty
    assert "LEFT JOIN ac_org o" in pretty
    assert "FROM m_c_cons AS a" not in pretty
    # WHERE 顶层 AND 逐行换行
    lines = [line.strip() for line in pretty.splitlines()]
    assert any(line.startswith("AND a.status_code <> '9'") for line in lines)
    assert any(line.startswith("AND a.volt_code = 'AC00101'") for line in lines)
    # 与原 SQL 100% AST 语义等价
    assert sqlglot.parse_one(sql, dialect="mysql").sql(dialect="mysql") == sqlglot.parse_one(
        pretty, dialect="mysql"
    ).sql(dialect="mysql")


def test_pretty_doris_compatible_group_concat_current_date_and_interval():
    sql = (
        "SELECT bc.cons_id, GROUP_CONCAT(DISTINCT ct.mobile) AS mobiles, "
        "GROUP_CONCAT(ct.contact_name SEPARATOR ',') AS names, "
        "GROUP_CONCAT(DISTINCT ct.mobile SEPARATOR ';') AS semi_mobiles, "
        "DATE_SUB(CURDATE(), INTERVAL 1 YEAR) AS one_year_ago "
        "FROM m_c_cons_contact_rela bc JOIN m_c_contact ct ON ct.id = bc.contact_id "
        "GROUP BY bc.cons_id"
    )
    pretty = pretty_sql(sql)
    # 默认逗号分隔省略 SEPARATOR ','，兼容 Apache Doris 与 MySQL
    assert "GROUP_CONCAT(DISTINCT ct.mobile) AS mobiles" in pretty
    assert "GROUP_CONCAT(ct.contact_name) AS names" in pretty
    assert "SEPARATOR ','" not in pretty
    # 非逗号自定义分隔符原样保留
    assert "GROUP_CONCAT(DISTINCT ct.mobile SEPARATOR ';') AS semi_mobiles" in pretty
    # CURRENT_DATE 带括号、INTERVAL 整数不加引号
    assert "DATE_SUB(CURRENT_DATE(), INTERVAL 1 YEAR) AS one_year_ago" in pretty
    # 与原 SQL 100% MySQL AST 语义等价
    assert sqlglot.parse_one(sql, dialect="mysql").sql(dialect="mysql") == sqlglot.parse_one(
        pretty, dialect="mysql"
    ).sql(dialect="mysql")
