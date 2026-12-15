"""M7 多知识库测试：迁移列、ds 缓存隔离、枚举优先级、SCHEMA 档位、会话 ds 固定。"""

import json

import pytest
from sqlalchemy import delete, func, inspect, select

from app.core.db import PlatformSession, platform_engine
from app.models import (
    AppConfig,
    ChatSession,
    CodeDict,
    ColumnDict,
    ColumnEnum,
    Datasource,
    Glossary,
    SqlExample,
    TableDict,
)
from app.services import orchestrator
from app.services.exec_verifier import ExecResult
from app.services.llm_client import LlmResult
from app.services.schema_context import schema_context

TEMP_PREFIX = "M7测试_"


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def _user_headers(client, operator="M7测试员"):
    response = client.post(
        "/api/auth/login",
        json={"password": "sqlgen@2026", "operatorName": operator},
    )
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


def _make_datasource(name_suffix: str, db_schema: str = "demo_marketing") -> int:
    with PlatformSession() as db:
        row = Datasource(
            name=TEMP_PREFIX + name_suffix,
            db_type="mysql",
            jdbc_url="mysql+pymysql://u:p@127.0.0.1:3306/demo_marketing",
            username="u",
            password_enc="p",
            db_schema=db_schema,
            display_name="测试知识库" + name_suffix,
            enabled=1,
            is_default=0,
        )
        db.add(row)
        db.commit()
        return row.id


def _cleanup_datasource(ds_id: int) -> None:
    with PlatformSession() as db:
        db.execute(delete(ColumnEnum).where(ColumnEnum.ds_id == ds_id))
        db.execute(delete(ColumnDict).where(ColumnDict.ds_id == ds_id))
        db.execute(delete(TableDict).where(TableDict.ds_id == ds_id))
        db.execute(delete(CodeDict).where(CodeDict.ds_id == ds_id))
        db.execute(delete(Datasource).where(Datasource.id == ds_id))
        db.commit()
    schema_context.refresh()


# ---------- 迁移 & 演示数据 ----------
def test_migration_0003_columns_exist():
    inspector = inspect(platform_engine)
    tables = set(inspector.get_table_names())
    assert "t_code_dict" in tables

    code_columns = {item["name"] for item in inspector.get_columns("t_code_dict")}
    assert {
        "ds_id", "code_type", "code_value", "code_name",
        "parent_value", "source", "review_status", "sync_at",
    } <= code_columns

    table_columns = {item["name"] for item in inspector.get_columns("t_table_dict")}
    assert {"pool_status", "source"} <= table_columns
    column_columns = {item["name"] for item in inspector.get_columns("t_column_dict")}
    assert {"source", "is_generated", "is_deprecated"} <= column_columns
    glossary_columns = {item["name"] for item in inspector.get_columns("t_glossary")}
    assert "ds_id" in glossary_columns
    assert "ds_id" in {item["name"] for item in inspector.get_columns("t_sql_example")}
    assert "ds_id" in {item["name"] for item in inspector.get_columns("t_chat_session")}
    ds_columns = {item["name"] for item in inspector.get_columns("t_datasource")}
    assert {"display_name", "sort_no", "enabled"} <= ds_columns


def test_demo_data_intact():
    with PlatformSession() as db:
        assert int(db.execute(
            select(func.count(TableDict.id)).where(TableDict.ds_id == 1)
        ).scalar_one()) == 9
        reviewed = int(db.execute(
            select(func.count(ColumnDict.id)).where(
                ColumnDict.ds_id == 1, ColumnDict.review_status.in_((1, 3))
            )
        ).scalar_one())
        assert reviewed >= 51
        pool1 = int(db.execute(
            select(func.count(TableDict.id)).where(
                TableDict.ds_id == 1, TableDict.pool_status == 1
            )
        ).scalar_one())
        assert pool1 == 9
        assert int(db.execute(
            select(func.count(Glossary.id)).where(Glossary.ds_id == 1)
        ).scalar_one()) == 17
        assert int(db.execute(
            select(func.count(SqlExample.id)).where(SqlExample.ds_id == 1)
        ).scalar_one()) == 20


# ---------- 多库缓存隔离 ----------
def test_multi_ds_cache_isolation():
    ds_a = _make_datasource("A")
    ds_b = _make_datasource("B")
    try:
        with PlatformSession() as db:
            for ds_id, columns in ((ds_a, ["col_a"]), (ds_b, ["col_b"])):
                table = TableDict(
                    ds_id=ds_id, table_name="t_m7_shared", business_name="共享名表",
                    pool_status=1, source="SYNC",
                )
                db.add(table)
                db.flush()
                for column_name in columns:
                    db.add(
                        ColumnDict(
                            ds_id=ds_id, table_name="t_m7_shared", column_name=column_name,
                            business_name="中文_" + column_name, review_status=1,
                        )
                    )
            db.commit()
        schema_context.refresh()

        text_a = schema_context.build_schema_text(ds_id=ds_a)
        text_b = schema_context.build_schema_text(ds_id=ds_b)
        assert "col_a" in text_a and "col_b" not in text_a
        assert "col_b" in text_b and "col_a" not in text_b
        assert schema_context.get_whitelist(ds_a)["t_m7_shared"] == {"col_a"}
        assert schema_context.get_whitelist(ds_b)["t_m7_shared"] == {"col_b"}
        # 演示库不受影响
        assert "c_khxx" in schema_context.build_schema_text(ds_id=1)
    finally:
        _cleanup_datasource(ds_a)
        _cleanup_datasource(ds_b)


def test_pool_status_filters_injection_and_whitelist():
    ds_id = _make_datasource("POOL")
    try:
        with PlatformSession() as db:
            for table_name, pool_status in (("t_pool_core", 1), ("t_pool_watch", 2)):
                db.add(
                    TableDict(
                        ds_id=ds_id, table_name=table_name, business_name=table_name,
                        pool_status=pool_status,
                    )
                )
                db.add(
                    ColumnDict(
                        ds_id=ds_id, table_name=table_name, column_name="c1",
                        business_name="字段1", review_status=1,
                    )
                )
            db.commit()
        schema_context.refresh(ds_id)

        text = schema_context.build_schema_text(ds_id=ds_id)
        assert "t_pool_core" in text
        assert "t_pool_watch" not in text
        whitelist = schema_context.get_whitelist(ds_id)
        assert set(whitelist) == {"t_pool_core"}
    finally:
        _cleanup_datasource(ds_id)


# ---------- 枚举优先级 ----------
def test_code_dict_wins_over_column_enum():
    ds_id = _make_datasource("CODE")
    try:
        with PlatformSession() as db:
            db.add(TableDict(
                ds_id=ds_id, table_name="t_code_demo", business_name="代码表",
                pool_status=1,
            ))
            db.add(ColumnDict(
                ds_id=ds_id, table_name="t_code_demo", column_name="elec_type_code",
                business_name="用电类型", review_status=1,
            ))
            # 字段采样枚举（旧机制）
            db.add(ColumnEnum(
                ds_id=ds_id, table_name="t_code_demo", column_name="elec_type_code",
                enum_value="905", enum_label="旧枚举名", review_status=1,
            ))
            # 权威代码字典（新机制）应优先
            db.add(CodeDict(
                ds_id=ds_id, code_type="elecTypeCode",
                code_value="905", code_name="政策性交叉补贴", review_status=1,
            ))
            db.commit()
        schema_context.refresh(ds_id)

        text = schema_context.build_schema_text(ds_id=ds_id)
        assert "政策性交叉补贴" in text
        assert "旧枚举名" not in text
    finally:
        _cleanup_datasource(ds_id)


# ---------- SCHEMA 档位 ----------
def test_schema_mode_only_runs_explain(monkeypatch):
    calls = {"explain": 0, "verify": 0}

    def fake_explain(sql, ds_id=None):
        calls["explain"] += 1
        return ExecResult(ok=True, elapsed_ms=1)

    def forbidden_verify(sql, ds_id=None):
        calls["verify"] += 1
        raise AssertionError("SCHEMA 档位不允许真实执行 SQL")

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        return LlmResult(
            content=json.dumps({"sql": "SELECT khbh, khmc FROM c_khxx LIMIT 5"},
                               ensure_ascii=False),
            prompt_tokens=10, completion_tokens=5, elapsed_ms=1, ok=True, model="fake",
        )

    monkeypatch.setattr(orchestrator, "explain", fake_explain)
    monkeypatch.setattr(orchestrator, "verify", forbidden_verify)
    monkeypatch.setattr(orchestrator.llm_client, "chat", fake_chat)
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "SCHEMA")

    result = None
    stages = []
    for event in orchestrator.run(None, "查询客户", "M7测试员", persist=False, ds_id=1):
        if event.event == "stage":
            stages.append(event.data["stage"])
        elif event.event == "result":
            result = event.data["message"]

    assert calls == {"explain": 1, "verify": 0}
    assert "VERIFYING" in stages
    assert result is not None
    assert result["execStatus"] == "SCHEMA_OK"
    assert result["rows"] == [] and result["rowCount"] is None
    assert result["knowledgeBaseId"] == 1


def test_real_explain_against_demo_db():
    """真实 EXPLAIN 一条 demo SQL：结构校验通过且不返回数据。"""
    from app.services.exec_verifier import explain

    result = explain("SELECT khbh, khmc FROM c_khxx", ds_id=1)
    assert result.ok is True, result.error
    assert result.rows == [] and result.columns == []


# ---------- 会话 ds 固定 ----------
def test_session_cannot_switch_knowledge_base(client):
    operator = "M7绑定测试员"
    with PlatformSession() as db:
        session = ChatSession(title="绑定测试", operator_name=operator, message_count=0, ds_id=1)
        db.add(session)
        db.commit()
        session_id = session.id
    try:
        headers = _user_headers(client, operator)
        response = client.post(
            "/api/chat/messages",
            headers=headers,
            json={"sessionId": session_id, "knowledgeBaseId": 2, "question": "换库测试"},
        )
        body = response.json()
        assert body["code"] == 400
        assert "不能切换知识库" in body["msg"]
    finally:
        with PlatformSession() as db:
            db.execute(delete(ChatSession).where(ChatSession.id == session_id))
            db.commit()


# ---------- 知识库列表 ----------
def test_knowledge_bases_endpoint(client):
    headers = _user_headers(client)
    body = client.get("/api/knowledge-bases", headers=headers).json()
    assert body["code"] == 0, body
    items = body["data"]
    assert isinstance(items, list) and len(items) >= 1
    demo = next(item for item in items if item["id"] == 1)
    assert demo["name"] == "本地示例库"
    assert demo["displayName"] == "本地示例库"
    assert demo["poolTableCount"] == 9
    assert demo["isDefault"] is True
    assert demo["enabled"] is True


# ---------- 数据源展示字段 ----------
def test_datasource_display_fields(client):
    headers = _admin_headers(client)
    created = client.post(
        "/api/admin/datasources",
        headers=headers,
        json={
            "name": TEMP_PREFIX + "展示",
            "jdbcUrl": "mysql+pymysql://u:p@127.0.0.1:3306/demo_marketing",
            "username": "u",
            "password": "p",
            "dbSchema": "demo_marketing",
            "displayName": "展示名",
            "sortNo": 99,
            "enabled": False,
        },
    ).json()
    assert created["code"] == 0, created
    ds_id = created["data"]["id"]
    try:
        listing = client.get("/api/admin/datasources", headers=headers).json()["data"]["list"]
        row = next(item for item in listing if item["id"] == ds_id)
        assert row["displayName"] == "展示名"
        assert row["sortNo"] == 99
        assert row["enabled"] is False

        updated = client.put(
            f"/api/admin/datasources/{ds_id}",
            headers=headers,
            json={"displayName": "新展示名", "enabled": True, "isDefault": False},
        ).json()
        assert updated["code"] == 0, updated
        assert updated["data"]["displayName"] == "新展示名"
        assert updated["data"]["enabled"] is True
    finally:
        client.delete(f"/api/admin/datasources/{ds_id}", headers=headers)
        schema_context.refresh()

