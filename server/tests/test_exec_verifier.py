"""试跑验证器测试：外层 LIMIT 包装、真实执行、报错捕获、JSON 安全。"""

import json

from app.services import exec_verifier
from app.services.exec_verifier import build_wrapped_sql, check_read_only, verify


def test_build_wrapped_sql_wraps_without_touching_original():
    original = "SELECT khbh FROM c_khxx"
    wrapped = build_wrapped_sql(original)
    assert wrapped.startswith("SELECT * FROM (")
    assert "LIMIT 2001" in wrapped
    assert original in wrapped
    # 原 SQL 没被修改
    assert original == "SELECT khbh FROM c_khxx"


def test_build_wrapped_sql_strips_trailing_semicolon():
    wrapped = build_wrapped_sql("SELECT 1;")
    assert ";" not in wrapped
    assert "SELECT 1" in wrapped


def test_verify_success_returns_columns_and_preview(knowledge_ready):
    result = verify("SELECT khbh, khmc FROM c_khxx LIMIT 5")
    assert result.ok is True
    assert result.error is None
    assert result.row_count == 5
    assert result.columns == ["khbh", "khmc"]
    assert 0 < len(result.rows) <= exec_verifier.PREVIEW_ROWS
    assert len(result.rows[0]) == 2
    assert result.elapsed_ms >= 0


def test_verify_zero_rows_is_ok(knowledge_ready):
    result = verify("SELECT khbh FROM c_khxx WHERE 1 = 0")
    assert result.ok is True
    assert result.row_count == 0
    assert result.rows == []


def test_verify_catches_sql_error(knowledge_ready):
    result = verify("SELECT not_exist_col FROM c_khxx")
    assert result.ok is False
    assert result.error
    assert "not_exist_col" in result.error or "Unknown column" in result.error
    assert result.rows == []


def test_verify_result_is_json_serializable(knowledge_ready):
    """Decimal / 日期等类型必须转成 JSON 安全类型。"""
    result = verify("SELECT khbh, lrrq FROM c_khxx LIMIT 3")
    assert result.ok is True
    json.dumps(result.rows)  # 不抛异常即通过
    for row in result.rows:
        assert isinstance(row[1], str)  # 日期转成了字符串


def test_preview_is_limited_to_10_rows(knowledge_ready):
    result = verify("SELECT khbh FROM c_khxx")
    assert result.ok is True
    assert len(result.rows) <= exec_verifier.PREVIEW_ROWS
    # row_count 是真实行数（不因预览 10 行而变小）
    assert result.row_count >= len(result.rows)


def test_percent_in_sql_is_not_formatted_by_driver(knowledge_ready):
    """回归测试：DATE_FORMAT 的 '%Y%m' 不能被 PyMySQL 当 Python 格式化符。"""
    result = verify("SELECT khbh, DATE_FORMAT(lrrq, '%Y%m') AS ym FROM c_khxx LIMIT 3")
    assert result.ok is True, result.error
    assert len(result.rows) >= 1
    assert isinstance(result.rows[0][1], str)


def test_row_count_is_capped_at_2000(knowledge_ready):
    """超过 2000 行时 row_count=2000 且 row_count_capped=True。"""
    result = verify("SELECT a.khbh FROM c_khxx a CROSS JOIN c_khxx b")
    assert result.ok is True, result.error
    assert result.row_count == exec_verifier.MAX_ROWS
    assert result.row_count_capped is True


def test_check_read_only_does_not_raise():
    check_read_only()
