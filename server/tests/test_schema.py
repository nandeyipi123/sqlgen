"""数据库结构与种子数据测试（对照 docs/08-数据库DDL.sql）。"""

import bcrypt
from sqlalchemy import inspect, select

from app.core.db import PlatformSession, platform_engine
from app.models import AppConfig, PromptTemplate

EXPECTED_TABLES = {
    "t_app_config",
    "t_datasource",
    "t_table_dict",
    "t_column_dict",
    "t_column_enum",
    "t_glossary",
    "t_sql_example",
    "t_chat_session",
    "t_chat_message",
    "t_llm_call_log",
    "t_prompt_template",
}


def test_all_11_tables_created():
    """alembic upgrade head 后 11 张表都在。"""
    existing = set(inspect(platform_engine).get_table_names())
    missing = EXPECTED_TABLES - existing
    assert not missing, f"缺少表：{missing}"


def test_app_config_seeded():
    """种子配置项齐全，密码哈希能用初始密码校验通过。"""
    with PlatformSession() as db:
        login_row = db.get(AppConfig, "login_password")
        assert login_row is not None, "login_password 未写入种子"
        assert bcrypt.checkpw(b"sqlgen@2026", login_row.config_value.encode("utf-8"))

        admin_row = db.get(AppConfig, "admin_password")
        assert admin_row is not None
        assert bcrypt.checkpw(b"admin@2026", admin_row.config_value.encode("utf-8"))

        # 试跑档位可在管理端运行时切换（AUTO/MANUAL/SCHEMA/OFF），这里只校验值合法
        assert db.get(AppConfig, "exec_verify_mode").config_value in {"AUTO", "MANUAL", "SCHEMA", "OFF"}
        assert db.get(AppConfig, "daily_token_budget").config_value == "2000000"
        # 模型名可由管理端在库里调整（本次线上是 deepseek-flash），种子校验只要求存在且非空
        model_row = db.get(AppConfig, "llm_model")
        assert model_row is not None and model_row.config_value


def test_prompt_templates_seeded():
    """5 段全局提示词 + 允许 O8 库级模板 GENERATE_DS_<id> / REPAIR_DS_<id>。"""
    import re

    with PlatformSession() as db:
        codes = set(db.scalars(select(PromptTemplate.code)).all())
    global_codes = {
        "GENERATE",
        "REPAIR",
        "COLUMN_NAMING",
        "ENUM_LABELING",
        "EXAMPLE_DESCRIBE",
    }
    assert global_codes <= codes
    assert all(
        code in global_codes or re.match(r"^(GENERATE|REPAIR)_DS_\d+$", code)
        for code in codes
    ), f"出现未放行的提示词 code：{codes - global_codes}"


def test_chat_message_json_columns():
    """assumptions / tables_used / columns_json / rows_preview 必须是 JSON 类型。"""
    columns = {item["name"]: item for item in inspect(platform_engine).get_columns("t_chat_message")}
    for name in ("assumptions", "tables_used", "columns_json", "rows_preview"):
        assert name in columns, f"缺少列：{name}"
        assert "JSON" in str(columns[name]["type"]).upper(), f"{name} 不是 JSON 类型"
