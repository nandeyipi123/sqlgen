"""M13 测试：范例 dsId 归属、LLM 日志按库、字段→code_type 映射。"""

import json
from datetime import datetime

from sqlalchemy import delete, select

from app.core.db import PlatformSession
from app.models import ChatMessage, ChatSession, LlmCallLog, SqlExample
from app.services import example_admin
from app.services.llm_client import LlmResult


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def _user_headers(client, operator="M13测试员"):
    response = client.post(
        "/api/auth/login", json={"password": "sqlgen@2026", "operatorName": operator}
    )
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


def test_example_create_import_update_ds(client):
    headers = _admin_headers(client)

    def ds2_total():
        return client.get("/api/admin/examples?dsId=2&size=100", headers=headers).json()["data"]["total"]

    before = ds2_total()
    created = client.post(
        "/api/admin/examples",
        headers=headers,
        json={
            "dsId": 2,
            "question": "M13测试问题：营销库欠费",
            "sqlText": "SELECT 1",
            "domain": "电费",
        },
    ).json()
    assert created["code"] == 0, created
    example_id = created["data"]["id"]
    assert created["data"]["dsId"] == 2
    try:
        with PlatformSession() as db:
            assert db.get(SqlExample, example_id).ds_id == 2
        assert ds2_total() == before + 1

        # PUT 改归属：跨库移动
        moved = client.put(
            f"/api/admin/examples/{example_id}", headers=headers, json={"dsId": 1}
        ).json()
        assert moved["code"] == 0, moved
        assert moved["data"]["dsId"] == 1

        # import 指定 ds2
        imported = client.post(
            "/api/admin/examples/import",
            headers=headers,
            json={"dsId": 2, "sqlTexts": ["SELECT 2"]},
        ).json()
        assert imported["code"] == 0, imported
        import_id = imported["data"]["items"][0]["id"]
        with PlatformSession() as db:
            assert db.get(SqlExample, import_id).ds_id == 2
        assert ds2_total() == before + 1  # 新建那条已移到 ds1，导入这条 +1

        # 未知 dsId → 400
        assert client.post(
            "/api/admin/examples",
            headers=headers,
            json={"dsId": 999, "question": "x", "sqlText": "SELECT 1"},
        ).json()["code"] == 400
        assert client.post(
            "/api/admin/examples/import",
            headers=headers,
            json={"dsId": 999, "sqlTexts": ["SELECT 1"]},
        ).json()["code"] == 400
    finally:
        with PlatformSession() as db:
            db.execute(
                delete(SqlExample).where(
                    SqlExample.question.like("M13测试问题%")
                )
            )
            db.execute(delete(SqlExample).where(SqlExample.sql_text == "SELECT 2"))
            db.commit()


def test_ai_describe_ds_filter(client, monkeypatch):
    headers = _admin_headers(client)
    with PlatformSession() as db:
        ds1 = SqlExample(ds_id=1, question="", sql_text="SELECT 11", source="IMPORT", verified=0, enabled=0)
        ds2 = SqlExample(ds_id=2, question="", sql_text="SELECT 22", source="IMPORT", verified=0, enabled=0)
        db.add_all([ds1, ds2])
        db.commit()
        ds1_id, ds2_id = ds1.id, ds2.id

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        return LlmResult(
            content=json.dumps({"question": "M13生成的描述", "domain": "其他"}, ensure_ascii=False),
            prompt_tokens=10, completion_tokens=5, elapsed_ms=1, ok=True, model="fake",
        )

    monkeypatch.setattr(example_admin.llm_client, "chat", fake_chat)
    try:
        body = client.post(
            "/api/admin/examples/ai-describe",
            headers=headers,
            json={"ids": [ds1_id, ds2_id], "dsId": 2},
        ).json()
        assert body["code"] == 0, body
        assert body["data"]["updated"] == 1
        assert body["data"]["skipped"] == 1
        with PlatformSession() as db:
            assert db.get(SqlExample, ds1_id).question == ""
            assert db.get(SqlExample, ds2_id).question == "M13生成的描述"
    finally:
        with PlatformSession() as db:
            db.execute(delete(SqlExample).where(SqlExample.id.in_((ds1_id, ds2_id))))
            db.commit()


def test_save_example_follows_session_ds(client):
    operator = "M13存范例员"
    with PlatformSession() as db:
        session = ChatSession(title="ds2会话", operator_name=operator, message_count=2, ds_id=2)
        db.add(session)
        db.flush()
        user = ChatMessage(session_id=session.id, role="USER", operator_name=operator, question="M13会话问题")
        assistant = ChatMessage(
            session_id=session.id, role="ASSISTANT", operator_name=operator,
            question="M13会话问题", sql_text="SELECT 33", exec_status="OK",
        )
        db.add_all([user, assistant])
        db.commit()
        session_id, message_id = session.id, assistant.id
    try:
        headers = _user_headers(client, operator)
        body = client.post(
            f"/api/chat/messages/{message_id}/save-example", headers=headers, json={}
        ).json()
        assert body["code"] == 0, body
        example_id = body["data"]["exampleId"]
        with PlatformSession() as db:
            assert db.get(SqlExample, example_id).ds_id == 2
    finally:
        with PlatformSession() as db:
            db.execute(delete(ChatMessage).where(ChatMessage.session_id == session_id))
            db.execute(delete(ChatSession).where(ChatSession.id == session_id))
            db.execute(delete(SqlExample).where(SqlExample.question == "M13会话问题"))
            db.commit()


def test_llm_logs_ds_filter(client):
    headers = _admin_headers(client)
    with PlatformSession() as db:
        session = ChatSession(title="M13日志会话", operator_name="M13日志员", message_count=0, ds_id=2)
        db.add(session)
        db.flush()
        log_ds2 = LlmCallLog(
            session_id=session.id, call_type="GENERATE", model="fake",
            total_tokens=1, cost=0, elapsed_ms=1, ok=1, created_at=datetime.now(),
        )
        log_no_session = LlmCallLog(
            session_id=None, call_type="GENERATE", model="fake",
            total_tokens=1, cost=0, elapsed_ms=1, ok=1, created_at=datetime.now(),
        )
        db.add_all([log_ds2, log_no_session])
        db.commit()
        session_id, log_ids = session.id, (log_ds2.id, log_no_session.id)
    try:
        filtered = client.get("/api/admin/logs/llm?dsId=2&size=100", headers=headers).json()["data"]
        assert filtered["total"] >= 1
        assert all(item["knowledgeBaseId"] == 2 for item in filtered["list"])
        assert "session_id 为空" in (filtered["note"] or "")
        assert filtered["excludedNoSession"] >= 1
        ds1_logs = client.get(
            "/api/admin/logs/llm?dsId=1&size=100", headers=headers
        ).json()["data"]["list"]
        assert all(item["knowledgeBaseId"] != 2 for item in ds1_logs)
    finally:
        with PlatformSession() as db:
            db.execute(delete(LlmCallLog).where(LlmCallLog.id.in_(log_ids)))
            db.execute(delete(ChatSession).where(ChatSession.id == session_id))
            db.commit()


def test_field_codes_mapping(client):
    headers = _admin_headers(client)
    # epmp：elec_type_code → elecTypeCode
    body = client.get(
        "/api/admin/enums/field-codes?dsId=2&tableName=m_c_cons&columnName=elec_type_code",
        headers=headers,
    ).json()
    assert body["code"] == 0, body
    data = body["data"]
    assert data["codeType"] == "elecTypeCode"
    assert data["source"] == "CODE_DICT"
    assert data["total"] == len(data["list"]) > 0
    values = {item["value"] for item in data["list"]}
    assert "905" in values and "445" in values

    # demo：字段枚举回退
    demo = client.get(
        "/api/admin/enums/field-codes?dsId=1&tableName=c_tq&columnName=gds",
        headers=headers,
    ).json()["data"]
    assert demo["source"] == "COLUMN_ENUM"
    assert demo["total"] == 5

    # 普通字段：不报错，返回空 + hint
    plain = client.get(
        "/api/admin/enums/field-codes?dsId=2&tableName=m_c_cons&columnName=cons_name",
        headers=headers,
    ).json()["data"]
    assert plain["codeType"] is None and plain["list"] == [] and plain["hint"]

    # 参数/字段错误
    assert client.get(
        "/api/admin/enums/field-codes?dsId=2&tableName=m_c_cons", headers=headers
    ).json()["code"] == 400
    assert client.get(
        "/api/admin/enums/field-codes?dsId=2&tableName=m_c_cons&columnName=not_exist",
        headers=headers,
    ).json()["code"] == 400
    assert client.get(
        "/api/admin/enums/field-codes?dsId=999&tableName=m_c_cons&columnName=elec_type_code",
        headers=headers,
    ).json()["code"] == 400
