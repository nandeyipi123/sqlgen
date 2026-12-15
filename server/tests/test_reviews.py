"""SQL 问题审查闭环测试：前台提交、会话附加状态、管理端列表/处理/沉淀范例/删除。

测试纪律：所有造的数据在 finally 中按 id / 会话清理，避免污染本地库；
涉及范例自动入池的测试记录并恢复 t_table_dict.pool_status。
"""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select

from app.core.db import PlatformSession
from app.models import ChatMessage, ChatSession, SqlExample, SqlReview, TableDict


# ---------- 小工具 ----------
def _tag(name: str) -> str:
    return f"MREV测试-{name}-{uuid.uuid4().hex[:8]}"


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def _user_headers(client, operator: str):
    response = client.post(
        "/api/auth/login", json={"password": "sqlgen@2026", "operatorName": operator}
    )
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


def _create_chat(
    operator: str,
    question: str,
    sql: str = "SELECT khbh FROM c_khxx LIMIT 1",
    ds_id: int = 1,
) -> tuple[int, int, int]:
    """造一条 USER + ASSISTANT 消息，返回 (session_id, user_message_id, assistant_message_id)。"""
    with PlatformSession() as db:
        session = ChatSession(
            title="MREV", operator_name=operator, message_count=2, ds_id=ds_id
        )
        db.add(session)
        db.flush()
        user_msg = ChatMessage(
            session_id=session.id, role="USER", operator_name=operator, question=question
        )
        assistant_msg = ChatMessage(
            session_id=session.id,
            role="ASSISTANT",
            operator_name=operator,
            question=question,
            sql_text=sql,
            tables_used=["c_khxx"],
            exec_status="OK",
        )
        db.add_all([user_msg, assistant_msg])
        db.commit()
        return session.id, user_msg.id, assistant_msg.id


def _cleanup(
    session_ids: list[int] | None = None,
    example_ids: list[int] | None = None,
) -> None:
    """清理测试造的会话/消息/审查记录/范例。"""
    with PlatformSession() as db:
        if session_ids:
            db.execute(delete(SqlReview).where(SqlReview.session_id.in_(session_ids)))
            db.execute(delete(ChatMessage).where(ChatMessage.session_id.in_(session_ids)))
            db.execute(delete(ChatSession).where(ChatSession.id.in_(session_ids)))
        if example_ids:
            db.execute(delete(SqlExample).where(SqlExample.id.in_(example_ids)))
        db.commit()


def _review_count(message_id: int) -> int:
    with PlatformSession() as db:
        return int(
            db.execute(
                select(func.count(SqlReview.id)).where(SqlReview.message_id == message_id)
            ).scalar_one()
        )


def _example_count(question: str) -> int:
    with PlatformSession() as db:
        return int(
            db.execute(
                select(func.count(SqlExample.id)).where(SqlExample.question == question)
            ).scalar_one()
        )


def _db_status_counts(ds_id: int) -> dict[str, int]:
    with PlatformSession() as db:
        rows = db.execute(
            select(SqlReview.status, func.count(SqlReview.id))
            .where(SqlReview.ds_id == ds_id)
            .group_by(SqlReview.status)
        ).all()
        return {status: int(count) for status, count in rows}


def _get_pool_status(ds_id: int, table_name: str) -> int | None:
    with PlatformSession() as db:
        row = db.scalars(
            select(TableDict).where(
                TableDict.ds_id == ds_id, TableDict.table_name == table_name
            )
        ).first()
        return None if row is None else row.pool_status


def _set_pool_status(ds_id: int, table_name: str, pool_status: int) -> None:
    with PlatformSession() as db:
        row = db.scalars(
            select(TableDict).where(
                TableDict.ds_id == ds_id, TableDict.table_name == table_name
            )
        ).first()
        if row is not None:
            row.pool_status = pool_status
            db.commit()


# ---------- 1. 前台提交 userNote 为空/纯空格 → 400 ----------
def test_submit_review_rejects_empty_note(client):
    operator = _tag("空备注员")
    session_id, _, message_id = _create_chat(operator, _tag("空备注问题"))
    try:
        headers = _user_headers(client, operator)
        for bad_note in ("", "   ", "\t\n  "):
            body = client.post(
                f"/api/chat/messages/{message_id}/review",
                headers=headers,
                json={"userNote": bad_note, "issueTypes": ["SQL报错"]},
            ).json()
            assert body["code"] == 400, body
            assert "不能留空" in body["msg"], body
        assert _review_count(message_id) == 0, "空备注不能落库"
    finally:
        _cleanup([session_id])


# ---------- 2. 前台正常提交 → 会话消息带出审查状态 ----------
def test_submit_review_and_messages_attach_status(client):
    operator = _tag("正常提交员")
    question = _tag("会话问题")
    session_id, _, message_id = _create_chat(operator, question)
    try:
        headers = _user_headers(client, operator)
        note = "表选错了，应该按客户表关联查询"
        body = client.post(
            f"/api/chat/messages/{message_id}/review",
            headers=headers,
            json={"userNote": note, "issueTypes": ["表选错/缺表", "SQL报错"]},
        ).json()
        assert body["code"] == 0, body
        data = body["data"]
        assert data["messageId"] == message_id
        assert data["sessionId"] == session_id
        assert data["dsId"] == 1
        assert data["status"] == "PENDING"
        assert data["question"] == question
        assert data["generatedSql"] == "SELECT khbh FROM c_khxx LIMIT 1"
        assert data["tablesUsed"] == ["c_khxx"]
        assert data["execStatus"] == "OK"
        assert data["issueTypes"] == ["表选错/缺表", "SQL报错"]
        assert data["userNote"] == note
        assert data["reporterName"] == operator
        assert data["resolutionTypes"] == []

        messages = client.get(
            f"/api/chat/sessions/{session_id}/messages", headers=headers
        ).json()
        assert messages["code"] == 0, messages
        assistant = [m for m in messages["data"]["list"] if m["id"] == message_id]
        assert len(assistant) == 1
        item = assistant[0]
        assert item["role"] == "ASSISTANT"
        assert item["reviewStatus"] == "PENDING"
        assert item["reviewNote"] == note
        assert item["reviewIssueTypes"] == ["表选错/缺表", "SQL报错"]

        other = [m for m in messages["data"]["list"] if m["id"] != message_id]
        assert all("reviewStatus" not in m for m in other)
    finally:
        _cleanup([session_id])


# ---------- 3. 同消息重复提交幂等，仅更新备注 ----------
def test_submit_review_idempotent_update(client):
    operator = _tag("幂等提交员")
    session_id, _, message_id = _create_chat(operator, _tag("幂等问题"))
    try:
        headers = _user_headers(client, operator)
        first = client.post(
            f"/api/chat/messages/{message_id}/review",
            headers=headers,
            json={"userNote": "第一次备注", "issueTypes": ["其他"]},
        ).json()
        assert first["code"] == 0, first
        review_id = first["data"]["id"]

        second = client.post(
            f"/api/chat/messages/{message_id}/review",
            headers=headers,
            json={"userNote": "第二次备注", "issueTypes": ["SQL报错", "SQL报错"]},
        ).json()
        assert second["code"] == 0, second
        assert second["data"]["id"] == review_id, "同一消息不能重复插入"
        assert second["data"]["userNote"] == "第二次备注"
        assert second["data"]["issueTypes"] == ["SQL报错"], "问题类型应去重保序"
        assert second["data"]["status"] == "PENDING"
        assert _review_count(message_id) == 1

        # 已处理后再提交 → 重新回到 PENDING
        admin = _admin_headers(client)
        resolved = client.put(
            f"/api/admin/reviews/{review_id}",
            headers=admin,
            json={"status": "RESOLVED", "resolutionNote": "已处理"},
        ).json()
        assert resolved["code"] == 0, resolved
        assert resolved["data"]["review"]["resolvedAt"] is not None
        reopened = client.post(
            f"/api/chat/messages/{message_id}/review",
            headers=headers,
            json={"userNote": "又发现新问题", "issueTypes": ["业务口径不对"]},
        ).json()
        assert reopened["code"] == 0, reopened
        assert reopened["data"]["id"] == review_id
        assert reopened["data"]["status"] == "PENDING"
        assert reopened["data"]["resolvedAt"] is None
        assert _review_count(message_id) == 1
    finally:
        _cleanup([session_id])


# ---------- 4. 跨用户提交他人消息 → 拒绝 ----------
def test_submit_review_rejects_other_users_message(client):
    owner = _tag("属主")
    other = _tag("他人")
    session_id, _, message_id = _create_chat(owner, _tag("跨用户问题"))
    try:
        headers = _user_headers(client, other)
        body = client.post(
            f"/api/chat/messages/{message_id}/review",
            headers=headers,
            json={"userNote": "冒充提交", "issueTypes": ["其他"]},
        ).json()
        assert body["code"] == 400, body
        assert _review_count(message_id) == 0
    finally:
        _cleanup([session_id])


# ---------- 5. 管理端列表筛选 + counts + summary ----------
def test_admin_list_filters_and_counts(client):
    admin = _admin_headers(client)
    operator = _tag("列表员")
    token = _tag("列表关键字")
    session_ids: list[int] = []
    try:
        headers = _user_headers(client, operator)
        # ds1：3 条（PENDING / RESOLVED / IGNORED）
        sid1, _, mid1 = _create_chat(operator, f"{token} 枚举待处理", ds_id=1)
        sid2, _, mid2 = _create_chat(operator, f"{token} 表选错已处理", ds_id=1)
        sid3, _, mid3 = _create_chat(operator, f"{token} 枚举已忽略", ds_id=1)
        # ds2：1 条待处理（验证 dsId 隔离）
        sid4, _, mid4 = _create_chat(operator, f"{token} 跨库待处理", ds_id=2)
        session_ids.extend([sid1, sid2, sid3, sid4])

        r1 = client.post(
            f"/api/chat/messages/{mid1}/review",
            headers=headers,
            json={"userNote": "备注一", "issueTypes": ["缺枚举值"]},
        ).json()["data"]
        r2 = client.post(
            f"/api/chat/messages/{mid2}/review",
            headers=headers,
            json={"userNote": "备注二", "issueTypes": ["表选错/缺表"]},
        ).json()["data"]
        r3 = client.post(
            f"/api/chat/messages/{mid3}/review",
            headers=headers,
            json={"userNote": "备注三", "issueTypes": ["缺枚举值", "其他"]},
        ).json()["data"]
        r4 = client.post(
            f"/api/chat/messages/{mid4}/review",
            headers=headers,
            json={"userNote": "备注四", "issueTypes": ["缺枚举值"]},
        ).json()["data"]
        assert r4["dsId"] == 2

        assert client.put(
            f"/api/admin/reviews/{r2['id']}", headers=admin, json={"status": "RESOLVED"}
        ).json()["code"] == 0
        assert client.put(
            f"/api/admin/reviews/{r3['id']}", headers=admin, json={"status": "IGNORED"}
        ).json()["code"] == 0

        # dsId=1 + keyword 只返回本测试 3 条
        listed = client.get(
            "/api/admin/reviews",
            headers=admin,
            params={"dsId": 1, "keyword": token, "size": 100},
        ).json()
        assert listed["code"] == 0, listed
        data = listed["data"]
        assert data["total"] == 3
        assert {item["id"] for item in data["list"]} == {r1["id"], r2["id"], r3["id"]}
        assert all(item["dsId"] == 1 for item in data["list"])

        # 按状态筛选（含 ALL）
        pending = client.get(
            "/api/admin/reviews",
            headers=admin,
            params={"dsId": 1, "status": "PENDING", "keyword": token, "size": 100},
        ).json()["data"]
        assert pending["total"] == 1
        assert pending["list"][0]["id"] == r1["id"]
        all_status = client.get(
            "/api/admin/reviews",
            headers=admin,
            params={"dsId": 1, "status": "ALL", "keyword": token, "size": 100},
        ).json()["data"]
        assert all_status["total"] == 3

        # 按问题类型筛选（JSON 包含，分页 total 准确）
        enum_items = client.get(
            "/api/admin/reviews",
            headers=admin,
            params={"dsId": 1, "issueType": "缺枚举值", "keyword": token, "size": 100},
        ).json()["data"]
        assert enum_items["total"] == 2
        assert {item["id"] for item in enum_items["list"]} == {r1["id"], r3["id"]}
        table_items = client.get(
            "/api/admin/reviews",
            headers=admin,
            params={"dsId": 1, "issueType": "表选错/缺表", "keyword": token, "size": 100},
        ).json()["data"]
        assert table_items["total"] == 1
        assert table_items["list"][0]["id"] == r2["id"]

        # 非法筛选项 → 400
        assert client.get(
            "/api/admin/reviews",
            headers=admin,
            params={"dsId": 1, "status": "BAD"},
        ).json()["code"] == 400
        assert client.get(
            "/api/admin/reviews",
            headers=admin,
            params={"dsId": 1, "issueType": "不存在的类型"},
        ).json()["code"] == 400

        # counts 不受 status/keyword 筛选影响，并与数据库/ summary 一致
        db_counts = _db_status_counts(1)
        expected_counts = {
            "PENDING": db_counts.get("PENDING", 0),
            "RESOLVED": db_counts.get("RESOLVED", 0),
            "IGNORED": db_counts.get("IGNORED", 0),
        }
        assert data["counts"] == expected_counts

        summary = client.get(
            "/api/admin/reviews/summary", headers=admin, params={"dsId": 1}
        ).json()
        assert summary["code"] == 0, summary
        summary_data = summary["data"]
        assert summary_data["pending"] == expected_counts["PENDING"]
        assert summary_data["resolved"] == expected_counts["RESOLVED"]
        assert summary_data["ignored"] == expected_counts["IGNORED"]
        assert summary_data["total"] == sum(expected_counts.values())

        # dsId=2 统计也准确
        db_counts_ds2 = _db_status_counts(2)
        summary_ds2 = client.get(
            "/api/admin/reviews/summary", headers=admin, params={"dsId": 2}
        ).json()["data"]
        assert summary_ds2["pending"] == db_counts_ds2.get("PENDING", 0)
        assert summary_ds2["total"] == sum(db_counts_ds2.values())
        ds2_list = client.get(
            "/api/admin/reviews",
            headers=admin,
            params={"dsId": 2, "keyword": token, "size": 100},
        ).json()["data"]
        assert ds2_list["total"] == 1
        assert ds2_list["list"][0]["id"] == r4["id"]
    finally:
        _cleanup(session_ids)


# ---------- 6. saveToExample 但未填 correctedSql → 400 ----------
def test_update_resolved_save_to_example_requires_corrected_sql(client):
    admin = _admin_headers(client)
    operator = _tag("缺SQL员")
    question = _tag("缺修正SQL问题")
    session_id, _, message_id = _create_chat(operator, question)
    review_id = None
    try:
        headers = _user_headers(client, operator)
        review_id = client.post(
            f"/api/chat/messages/{message_id}/review",
            headers=headers,
            json={"userNote": "需要修正", "issueTypes": ["SQL报错"]},
        ).json()["data"]["id"]

        for payload in (
            {"status": "RESOLVED", "saveToExample": True},
            {
                "status": "RESOLVED",
                "correctedSql": "   ",
                "saveToExample": True,
                "resolutionTypes": ["补口径"],
            },
        ):
            body = client.put(
                f"/api/admin/reviews/{review_id}", headers=admin, json=payload
            ).json()
            assert body["code"] == 400, body
            assert "修正后的正确 SQL" in body["msg"], body

        with PlatformSession() as db:
            row = db.get(SqlReview, review_id)
            assert row is not None
            assert row.status == "PENDING", "校验失败不能改动状态"
            assert row.example_id is None
            assert row.corrected_sql is None
        assert _example_count(question) == 0
    finally:
        _cleanup([session_id])


# ---------- 7. 修正 SQL + 沉淀范例（含 SELECT * 拦截、幂等不重复新建） ----------
def test_update_with_corrected_sql_and_save_to_example(client):
    admin = _admin_headers(client)
    operator = _tag("沉淀范例员")
    token = _tag("沉淀范例问题")
    session_id, _, message_id = _create_chat(operator, token)
    example_ids: list[int] = []
    original_pool = _get_pool_status(1, "c_khxx")
    try:
        headers = _user_headers(client, operator)
        review_id = client.post(
            f"/api/chat/messages/{message_id}/review",
            headers=headers,
            json={"userNote": "SQL 写错了", "issueTypes": ["字段不对/缺字段"]},
        ).json()["data"]["id"]

        # SELECT * 拦截
        bad = client.put(
            f"/api/admin/reviews/{review_id}",
            headers=admin,
            json={
                "status": "RESOLVED",
                "correctedSql": "SELECT * FROM c_khxx",
                "saveToExample": True,
                "resolutionTypes": ["补口径"],
            },
        ).json()
        assert bad["code"] == 400, bad
        assert "SELECT *" in bad["msg"], bad
        assert _example_count(token) == 0
        with PlatformSession() as db:
            row = db.get(SqlReview, review_id)
            assert row is not None and row.example_id is None and row.status == "PENDING"

        # 合法 SQL 成功入库并回写 example_id
        legal_sql = "SELECT khbh, khmc FROM c_khxx LIMIT 5"
        example_question = f"{token} 范例"
        ok = client.put(
            f"/api/admin/reviews/{review_id}",
            headers=admin,
            json={
                "status": "RESOLVED",
                "resolutionTypes": ["补口径", "补口径"],
                "resolutionNote": "  已修正  ",
                "correctedSql": f"  {legal_sql}  ",
                "saveToExample": True,
                "exampleQuestion": example_question,
                "exampleDomain": "客户档案",
            },
        ).json()
        assert ok["code"] == 0, ok
        review = ok["data"]["review"]
        example_result = ok["data"]["exampleResult"]
        assert review["status"] == "RESOLVED"
        assert review["correctedSql"] == legal_sql
        assert review["resolutionNote"] == "已修正"
        assert review["resolutionTypes"] == ["补口径", "加范例"]
        assert review["resolvedBy"] == "管理员"
        assert review["resolvedAt"] is not None
        assert example_result["created"] is True
        example_id = example_result["exampleId"]
        assert example_id
        assert review["exampleId"] == example_id
        for key in ("poolAddedTables", "noColumnTables", "missingTables"):
            assert isinstance(example_result[key], list), key
        example_ids.append(example_id)

        with PlatformSession() as db:
            ex = db.get(SqlExample, example_id)
            assert ex is not None
            assert ex.question == example_question
            assert ex.sql_text == legal_sql
            assert ex.ds_id == 1
            assert ex.verified == 1
            assert ex.enabled == 1
            assert ex.domain == "客户档案"
        assert _example_count(example_question) == 1

        # 再次更新同审查记录 → 复用原范例，不重复新建
        legal_sql_2 = "SELECT khbh, khmc FROM c_khxx LIMIT 10"
        second = client.put(
            f"/api/admin/reviews/{review_id}",
            headers=admin,
            json={
                "correctedSql": legal_sql_2,
                "saveToExample": True,
                "exampleQuestion": example_question,
                "exampleDomain": "电费",
            },
        ).json()
        assert second["code"] == 0, second
        second_result = second["data"]["exampleResult"]
        assert second_result["created"] is False
        assert second_result["exampleId"] == example_id
        assert second["data"]["review"]["exampleId"] == example_id
        assert second["data"]["review"]["status"] == "RESOLVED"
        assert second["data"]["review"]["correctedSql"] == legal_sql_2
        with PlatformSession() as db:
            ex = db.get(SqlExample, example_id)
            assert ex is not None
            assert ex.sql_text == legal_sql_2
            assert ex.question == example_question
            assert ex.domain == "电费"
            assert ex.verified == 1
            assert ex.enabled == 1
        assert _example_count(example_question) == 1
    finally:
        _cleanup([session_id], example_ids)
        if original_pool is not None:
            _set_pool_status(1, "c_khxx", original_pool)


# ---------- 8. 管理端 from-message 转入待审查 + 问答日志带出状态 ----------
def test_admin_from_message_and_chat_logs_attach_status(client):
    admin = _admin_headers(client)
    operator = _tag("日志转审核员")
    question = _tag("日志问题")
    session_id, _, message_id = _create_chat(operator, question)
    try:
        rejected = client.post(
            "/api/admin/reviews/from-message",
            headers=admin,
            json={"messageId": message_id, "userNote": "   ", "issueTypes": ["其他"]},
        ).json()
        assert rejected["code"] == 400, rejected
        assert "不能留空" in rejected["msg"]

        created = client.post(
            "/api/admin/reviews/from-message",
            headers=admin,
            json={
                "messageId": message_id,
                "userNote": "日志里发现口径不对",
                "issueTypes": ["SQL报错", "SQL报错"],
            },
        ).json()
        assert created["code"] == 0, created
        review = created["data"]
        assert review["status"] == "PENDING"
        assert review["reporterName"] == "管理员"
        assert review["issueTypes"] == ["SQL报错"]
        assert review["messageId"] == message_id
        assert review["question"] == question

        logs = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={"dsId": 1, "size": 100},
        ).json()
        assert logs["code"] == 0, logs
        matched = [item for item in logs["data"]["list"] if item["id"] == message_id]
        assert matched, "新造的消息应在问答日志中"
        assert matched[0]["reviewStatus"] == "PENDING"
        assert matched[0]["reviewId"] == review["id"]
    finally:
        _cleanup([session_id])


# ---------- 9. 删除审查记录后范例仍保留 ----------
def test_delete_review_keeps_example(client):
    admin = _admin_headers(client)
    operator = _tag("删除审查员")
    token = _tag("删除审查问题")
    session_id, _, message_id = _create_chat(operator, token)
    example_ids: list[int] = []
    original_pool = _get_pool_status(1, "c_khxx")
    try:
        headers = _user_headers(client, operator)
        review_id = client.post(
            f"/api/chat/messages/{message_id}/review",
            headers=headers,
            json={"userNote": "修正后入库", "issueTypes": ["缺枚举值"]},
        ).json()["data"]["id"]
        updated = client.put(
            f"/api/admin/reviews/{review_id}",
            headers=admin,
            json={
                "status": "RESOLVED",
                "correctedSql": "SELECT khbh, khmc FROM c_khxx LIMIT 5",
                "saveToExample": True,
                "exampleQuestion": f"{token} 范例",
            },
        ).json()
        assert updated["code"] == 0, updated
        example_id = updated["data"]["exampleResult"]["exampleId"]
        example_ids.append(example_id)

        deleted = client.delete(
            f"/api/admin/reviews/{review_id}", headers=admin
        ).json()
        assert deleted["code"] == 0, deleted
        with PlatformSession() as db:
            assert db.get(SqlReview, review_id) is None
            assert db.get(SqlExample, example_id) is not None, "删除审查记录不能删关联范例"
    finally:
        _cleanup([session_id], example_ids)
        if original_pool is not None:
            _set_pool_status(1, "c_khxx", original_pool)


# ---------- 10. 问答日志多条件筛选 + sqlPretty ----------
def test_admin_chat_logs_filters_and_sql_pretty(client):
    admin = _admin_headers(client)
    operator = _tag("日志筛选员")
    token = _tag("日志筛选关键字")
    original_sql = (
        "SELECT a.khbh, a.khmc FROM c_khxx a "
        "WHERE a.khbh = '1001' ORDER BY a.khbh"
    )
    sid1, _, mid1 = _create_chat(
        operator, f"{token} 第一问", sql=original_sql, ds_id=1
    )
    sid2, _, mid2 = _create_chat(
        operator, f"{token} 第二问", sql="SELECT khmc FROM c_khxx LIMIT 1", ds_id=1
    )
    try:
        # 指定两条消息的创建时间，用于日期范围筛选
        with PlatformSession() as db:
            row1 = db.get(ChatMessage, mid1)
            row2 = db.get(ChatMessage, mid2)
            assert row1 is not None and row2 is not None
            row1.created_at = datetime(2025, 1, 10, 9, 30, 0)
            row2.created_at = datetime(2025, 2, 15, 9, 30, 0)
            db.commit()

        # messageId 精确筛选，并返回格式化 SQL（原 SQL 不变）
        by_id = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={"dsId": 1, "messageId": mid1},
        ).json()
        assert by_id["code"] == 0, by_id
        assert by_id["data"]["total"] == 1
        item = by_id["data"]["list"][0]
        assert item["id"] == mid1
        assert item["sql"] == original_sql, "原始 sql 字段必须保持不变"
        assert item["sqlPretty"], "sqlPretty 不能为空"
        assert "\n" in item["sqlPretty"], "多行 SQL 应被格式化成多行文本"
        assert item["sqlPretty"] != original_sql

        # operatorName 模糊筛选（子串匹配）
        by_operator = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={"dsId": 1, "operatorName": operator[3:], "size": 100},
        ).json()
        assert by_operator["code"] == 0, by_operator
        assert by_operator["data"]["total"] == 2
        assert {row["id"] for row in by_operator["data"]["list"]} == {mid1, mid2}

        # dateFrom / dateTo 日期范围筛选
        feb = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={
                "dsId": 1,
                "operatorName": operator,
                "dateFrom": "2025-02-01",
                "dateTo": "2025-02-28",
            },
        ).json()
        assert feb["code"] == 0, feb
        assert feb["data"]["total"] == 1
        assert feb["data"]["list"][0]["id"] == mid2

        same_day = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={
                "dsId": 1,
                "operatorName": operator,
                "dateFrom": "2025-01-10",
                "dateTo": "2025-01-10",
            },
        ).json()
        assert same_day["code"] == 0, same_day
        assert same_day["data"]["total"] == 1
        assert same_day["data"]["list"][0]["id"] == mid1

        from_only = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={"dsId": 1, "operatorName": operator, "dateFrom": "2025-02-01"},
        ).json()
        assert from_only["code"] == 0, from_only
        assert [row["id"] for row in from_only["data"]["list"]] == [mid2]

        to_only = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={"dsId": 1, "operatorName": operator, "dateTo": "2025-01-31"},
        ).json()
        assert to_only["code"] == 0, to_only
        assert [row["id"] for row in to_only["data"]["list"]] == [mid1]

        # 非法日期 → 400
        bad_from = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={"dsId": 1, "dateFrom": "2025/01/01"},
        ).json()
        assert bad_from["code"] == 400, bad_from
        bad_to = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={"dsId": 1, "dateTo": "not-a-date"},
        ).json()
        assert bad_to["code"] == 400, bad_to

        # keyword 匹配问题
        by_question = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={
                "dsId": 1,
                "operatorName": operator,
                "keyword": f"{token} 第一问",
            },
        ).json()
        assert by_question["code"] == 0, by_question
        assert by_question["data"]["total"] == 1
        assert by_question["data"]["list"][0]["id"] == mid1

        # keyword 匹配 SQL
        by_sql = client.get(
            "/api/admin/logs/chat",
            headers=admin,
            params={
                "dsId": 1,
                "operatorName": operator,
                "keyword": "ORDER BY a.khbh",
            },
        ).json()
        assert by_sql["code"] == 0, by_sql
        assert by_sql["data"]["total"] == 1
        assert by_sql["data"]["list"][0]["id"] == mid1
    finally:
        _cleanup([sid1, sid2])


# ---------- 11. 审查列表按 messageId 筛选 + generatedSqlPretty ----------
def test_admin_reviews_filter_by_message_and_generated_sql_pretty(client):
    admin = _admin_headers(client)
    operator = _tag("审查消息筛选员")
    token = _tag("审查消息筛选问题")
    original_sql = (
        "SELECT a.khbh, a.khmc FROM c_khxx a "
        "WHERE a.khbh = '1001' ORDER BY a.khbh"
    )
    session_id, _, message_id = _create_chat(operator, token, sql=original_sql)
    try:
        headers = _user_headers(client, operator)
        submitted = client.post(
            f"/api/chat/messages/{message_id}/review",
            headers=headers,
            json={"userNote": "SQL 字段不对", "issueTypes": ["字段不对/缺字段"]},
        ).json()
        assert submitted["code"] == 0, submitted
        review_id = submitted["data"]["id"]
        assert submitted["data"]["generatedSql"] == original_sql
        assert "\n" in submitted["data"]["generatedSqlPretty"]

        by_message = client.get(
            "/api/admin/reviews",
            headers=admin,
            params={"dsId": 1, "messageId": message_id, "size": 100},
        ).json()
        assert by_message["code"] == 0, by_message
        data = by_message["data"]
        assert data["total"] == 1
        assert len(data["list"]) == 1
        item = data["list"][0]
        assert item["id"] == review_id
        assert item["messageId"] == message_id
        assert item["generatedSql"] == original_sql, "原始 generatedSql 保持不变"
        assert item["generatedSqlPretty"], "generatedSqlPretty 不能为空"
        assert "\n" in item["generatedSqlPretty"]
        assert item["generatedSqlPretty"] != item["generatedSql"]

        none_match = client.get(
            "/api/admin/reviews",
            headers=admin,
            params={"dsId": 1, "messageId": 999999999999},
        ).json()
        assert none_match["code"] == 0, none_match
        assert none_match["data"]["total"] == 0
        assert none_match["data"]["list"] == []
    finally:
        _cleanup([session_id])
