"""M29-B：案例 SQL 拒绝 SELECT * + 保存/启用自动入池 + 批量导入逐条校验。

测试纪律：临时改的 `pool_status` / 新增案例在 finally 里恢复或删除；
`schema_context.refresh` 用 spy 拦截（避免每次真加载 ds2 的 251 张表），
结束后用原始函数恢复快照。
"""

import pytest
from sqlalchemy import delete, func, select

from app.core.db import PlatformSession
from app.models import ChatMessage, ChatSession, ColumnDict, SqlExample, TableDict
from app.services import example_admin
from app.services.schema_context import schema_context

DS2 = 2
QUESTION_PREFIX = "M29B测试："
NO_COLUMN_TABLE = "m29b_no_column_tbl"
MISSING_TABLE = "m29b_no_such_table"


# ---------- 夹具 / 小工具 ----------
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


@pytest.fixture()
def refresh_spy(monkeypatch):
    """记录 schema_context.refresh 的调用参数；结束后用真实函数恢复 ds2 快照。"""
    calls: list[int | None] = []
    original = schema_context.refresh

    def fake_refresh(ds_id=None):
        calls.append(ds_id)

    monkeypatch.setattr(schema_context, "refresh", fake_refresh)
    yield calls
    # 此时 monkeypatch 尚未回滚，直接用原始绑定方法恢复快照
    original(DS2)


def _pick_pool_out_table() -> tuple[str, str, int]:
    """ds2 里 pool_status=0/2 且有字段的任意表 → (表名, 一个字段名, 原池状态)。"""
    with PlatformSession() as db:
        rows = db.scalars(
            select(TableDict)
            .where(TableDict.ds_id == DS2, TableDict.pool_status != 1)
            .order_by(TableDict.id)
        ).all()
        for row in rows:
            column_name = db.scalars(
                select(ColumnDict.column_name)
                .where(
                    ColumnDict.ds_id == DS2,
                    ColumnDict.table_name == row.table_name,
                )
                .order_by(ColumnDict.id)
                .limit(1)
            ).first()
            if column_name:
                return row.table_name, column_name, row.pool_status
    pytest.skip("ds2 没有 pool_status!=1 且有字段的表，跳过自动入池测试")


def _get_pool_status(table_name: str) -> int | None:
    with PlatformSession() as db:
        row = db.scalars(
            select(TableDict).where(
                TableDict.ds_id == DS2, TableDict.table_name == table_name
            )
        ).first()
        return None if row is None else row.pool_status


def _set_pool_status(table_name: str, pool_status: int) -> None:
    with PlatformSession() as db:
        row = db.scalars(
            select(TableDict).where(
                TableDict.ds_id == DS2, TableDict.table_name == table_name
            )
        ).first()
        if row is not None:
            row.pool_status = pool_status
            db.commit()


def _count_examples(question: str) -> int:
    with PlatformSession() as db:
        return int(
            db.execute(
                select(func.count(SqlExample.id)).where(SqlExample.question == question)
            ).scalar_one()
        )


def _delete_examples(question_like: str) -> None:
    with PlatformSession() as db:
        db.execute(delete(SqlExample).where(SqlExample.question.like(question_like)))
        db.commit()


def _delete_dict_table(table_name: str) -> None:
    with PlatformSession() as db:
        db.execute(
            delete(ColumnDict).where(
                ColumnDict.ds_id == DS2, ColumnDict.table_name == table_name
            )
        )
        db.execute(
            delete(TableDict).where(
                TableDict.ds_id == DS2, TableDict.table_name == table_name
            )
        )
        db.commit()


# ---------- 1. SELECT * 硬拒绝 / COUNT(*) 不误伤 ----------
def test_create_rejects_select_star_but_accepts_count_star(client):
    """`SELECT *` / `t.*` → 400 且不落库；`COUNT(*)` 不算 SELECT *，正常保存。"""
    headers = _admin_headers(client)
    rejected_question = QUESTION_PREFIX + "拒绝星号"
    ok_question = QUESTION_PREFIX + "COUNT星号合法"
    try:
        for bad_sql in ("SELECT * FROM c_khxx LIMIT 5", "SELECT a.* FROM c_khxx a LIMIT 5"):
            body = client.post(
                "/api/admin/examples",
                headers=headers,
                json={
                    "dsId": 1,
                    "question": rejected_question,
                    "sqlText": bad_sql,
                },
            ).json()
            assert body["code"] == 400, (bad_sql, body)
            assert "SELECT *" in body["msg"] and "不要用" in body["msg"]
        assert _count_examples(rejected_question) == 0, "被拒绝的案例不能落库"

        ok_sql = "SELECT COUNT(*) AS 客户数 FROM c_khxx"
        body = client.post(
            "/api/admin/examples",
            headers=headers,
            json={"dsId": 1, "question": ok_question, "sqlText": ok_sql},
        ).json()
        assert body["code"] == 0, body
        data = body["data"]
        assert data["sqlText"] == ok_sql
        assert data["poolAddedTables"] == []
        assert data["noColumnTables"] == []
        assert data["missingTables"] == []
    finally:
        _delete_examples(QUESTION_PREFIX + "%")


# ---------- 2. 新增案例自动入池 ----------
def test_create_example_auto_pools_referenced_table(client, refresh_spy):
    """新增案例引用 pool_status=0 的表（字典有字段）→ 自动置 1 并刷新一次。"""
    headers = _admin_headers(client)
    table, column, original_pool = _pick_pool_out_table()
    question = QUESTION_PREFIX + "自动入池"
    sql = f"SELECT {column} FROM {table} LIMIT 5"
    try:
        body = client.post(
            "/api/admin/examples",
            headers=headers,
            json={"dsId": DS2, "question": question, "sqlText": sql},
        ).json()
        assert body["code"] == 0, body
        data = body["data"]
        assert data["poolAddedTables"] == [table]
        assert data["noColumnTables"] == []
        assert data["missingTables"] == []
        assert _get_pool_status(table) == 1, "案例引用的表应自动入核心池"
        assert refresh_spy == [DS2], "有表入池时 schema 缓存必须且只刷新一次"

        # 再引用一次：已在池内，不重复报入池
        again = client.post(
            "/api/admin/examples",
            headers=headers,
            json={"dsId": DS2, "question": question + "二次", "sqlText": sql},
        ).json()
        assert again["code"] == 0, again
        assert again["data"]["poolAddedTables"] == []
    finally:
        _delete_examples(QUESTION_PREFIX + "%")
        _set_pool_status(table, original_pool)


# ---------- 3. 缺表提示（不阻断保存） ----------
def test_create_example_reports_missing_tables_and_still_saves(client, refresh_spy):
    headers = _admin_headers(client)
    question = QUESTION_PREFIX + "缺表"
    sql = f"SELECT id FROM {MISSING_TABLE} LIMIT 5"
    try:
        body = client.post(
            "/api/admin/examples",
            headers=headers,
            json={"dsId": DS2, "question": question, "sqlText": sql},
        ).json()
        assert body["code"] == 0, body
        data = body["data"]
        assert data["missingTables"] == [MISSING_TABLE]
        assert data["poolAddedTables"] == []
        assert _count_examples(question) == 1, "缺表不阻断保存"
        assert refresh_spy == [DS2], "有缺表时刷新一次"
    finally:
        _delete_examples(QUESTION_PREFIX + "%")


# ---------- 4. 字典有表但 0 字段 → noColumnTables，且不自动入池 ----------
def test_create_example_reports_no_column_tables_without_pooling(
    client, refresh_spy
):
    headers = _admin_headers(client)
    question = QUESTION_PREFIX + "无字段表"
    sql = f"SELECT id FROM {NO_COLUMN_TABLE} LIMIT 5"
    try:
        _delete_dict_table(NO_COLUMN_TABLE)
        with PlatformSession() as db:
            db.add(
                TableDict(
                    ds_id=DS2,
                    table_name=NO_COLUMN_TABLE,
                    pool_status=0,
                    source="MANUAL",
                    column_count=0,
                )
            )
            db.commit()

        body = client.post(
            "/api/admin/examples",
            headers=headers,
            json={"dsId": DS2, "question": question, "sqlText": sql},
        ).json()
        assert body["code"] == 0, body
        data = body["data"]
        assert data["noColumnTables"] == [NO_COLUMN_TABLE]
        assert data["poolAddedTables"] == []
        assert data["missingTables"] == []
        assert _get_pool_status(NO_COLUMN_TABLE) == 0, "无字段表不能自动入池"
        assert refresh_spy == [], "没有入池/缺表（只是无字段）不需要刷新"
    finally:
        _delete_examples(QUESTION_PREFIX + "%")
        _delete_dict_table(NO_COLUMN_TABLE)


# ---------- 5. 批量导入：逐条校验 + 不自动入池 ----------
def test_import_skips_select_star_and_does_not_pool(client):
    headers = _admin_headers(client)
    table, column, original_pool = _pick_pool_out_table()
    valid_sql = f"SELECT {column} FROM {table} LIMIT 5"
    bad_sql = f"SELECT * FROM {table}"
    imported_ids: list[int] = []
    try:
        body = client.post(
            "/api/admin/examples/import",
            headers=headers,
            json={"dsId": DS2, "sqlTexts": [bad_sql, valid_sql]},
        ).json()
        assert body["code"] == 0, body
        data = body["data"]
        assert isinstance(data, dict), f"import 的 data 应为对象：{type(data)}"
        assert len(data["items"]) == 1, "一条 SELECT * 被跳过，另一条正常导入"
        assert data["items"][0]["sqlText"] == valid_sql
        assert data["items"][0]["dsId"] == DS2
        assert len(data["rejected"]) == 1
        assert data["rejected"][0]["sqlText"] == bad_sql
        assert "SELECT *" in data["rejected"][0]["reason"]
        assert data["poolAddedTables"] == [], "批量导入不自动入池"
        imported_ids = [item["id"] for item in data["items"]]

        with PlatformSession() as db:
            row = db.get(SqlExample, imported_ids[0])
            assert row is not None
            assert row.enabled == 0, "导入默认停用"
            assert row.source == "IMPORT"
        assert _get_pool_status(table) == original_pool, "导入的案例不能自动改池状态"
    finally:
        with PlatformSession() as db:
            if imported_ids:
                db.execute(delete(SqlExample).where(SqlExample.id.in_(imported_ids)))
            db.commit()
        _set_pool_status(table, original_pool)


# ---------- 6. 启用停用案例 → 自动入池；停用不移出（只加不减） ----------
def test_enable_example_auto_pools_and_disable_keeps_pool(client, refresh_spy):
    headers = _admin_headers(client)
    table, column, original_pool = _pick_pool_out_table()
    valid_sql = f"SELECT {column} FROM {table} LIMIT 5"
    example_id = None
    try:
        imported = client.post(
            "/api/admin/examples/import",
            headers=headers,
            json={"dsId": DS2, "sqlTexts": [valid_sql]},
        ).json()
        assert imported["code"] == 0, imported
        example_id = imported["data"]["items"][0]["id"]
        assert _get_pool_status(table) == original_pool, "导入时不应入池"

        enabled = client.put(
            f"/api/admin/examples/{example_id}",
            headers=headers,
            json={"enabled": True},
        ).json()
        assert enabled["code"] == 0, enabled
        assert enabled["data"]["enabled"] is True
        assert enabled["data"]["poolAddedTables"] == [table]
        assert _get_pool_status(table) == 1, "启用案例应自动入池"
        assert refresh_spy == [DS2]

        disabled = client.put(
            f"/api/admin/examples/{example_id}",
            headers=headers,
            json={"enabled": False},
        ).json()
        assert disabled["code"] == 0, disabled
        assert _get_pool_status(table) == 1, "停用案例不移出表池（只加不减）"
        assert disabled["data"]["poolAddedTables"] == []
    finally:
        with PlatformSession() as db:
            if example_id is not None:
                db.execute(delete(SqlExample).where(SqlExample.id == example_id))
            db.commit()
        _set_pool_status(table, original_pool)


# ---------- 7. 对话【存为范例】：SELECT * 拒绝；合法 SQL 自动入池 ----------
def _create_chat_pair(operator: str, question: str, sql: str, ds_id: int = 1) -> tuple[int, int]:
    with PlatformSession() as db:
        session = ChatSession(
            title="M29B", operator_name=operator, message_count=2, ds_id=ds_id
        )
        db.add(session)
        db.flush()
        user = ChatMessage(
            session_id=session.id, role="USER", operator_name=operator, question=question
        )
        assistant = ChatMessage(
            session_id=session.id,
            role="ASSISTANT",
            operator_name=operator,
            question=question,
            sql_text=sql,
            exec_status="OK",
        )
        db.add_all([user, assistant])
        db.commit()
        return session.id, assistant.id


def _cleanup_chat(session_id: int, question: str) -> None:
    with PlatformSession() as db:
        db.execute(delete(ChatMessage).where(ChatMessage.session_id == session_id))
        db.execute(delete(ChatSession).where(ChatSession.id == session_id))
        db.execute(delete(SqlExample).where(SqlExample.question == question))
        db.commit()


def test_save_from_message_rejects_select_star(client):
    operator = "M29B存范例员"
    question = QUESTION_PREFIX + "存范例星号"
    session_id, message_id = _create_chat_pair(operator, question, "SELECT * FROM c_khxx")
    try:
        headers = _user_headers(client, operator)
        body = client.post(
            f"/api/chat/messages/{message_id}/save-example", headers=headers, json={}
        ).json()
        assert body["code"] == 400, body
        assert "SELECT *" in body["msg"]
        assert _count_examples(question) == 0, "被拒绝的消息不能存成范例"
    finally:
        _cleanup_chat(session_id, question)


def test_save_from_message_auto_pools(client, refresh_spy):
    operator = "M29B存范例员2"
    question = QUESTION_PREFIX + "存范例入池"
    table, column, original_pool = _pick_pool_out_table()
    sql = f"SELECT {column} FROM {table} LIMIT 5"
    session_id, message_id = _create_chat_pair(operator, question, sql, ds_id=DS2)
    try:
        headers = _user_headers(client, operator)
        body = client.post(
            f"/api/chat/messages/{message_id}/save-example", headers=headers, json={}
        ).json()
        assert body["code"] == 0, body
        data = body["data"]
        assert data["exampleId"]
        assert data["poolAddedTables"] == [table]
        assert _get_pool_status(table) == 1
        assert refresh_spy == [DS2]
    finally:
        _cleanup_chat(session_id, question)
        _set_pool_status(table, original_pool)


# ---------- 纯函数单测：SELECT * 检测边界 ----------
@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("SELECT * FROM c_khxx", True),
        ("select a.* from c_khxx a", True),
        ("SELECT a.*, b.khmc FROM c_bdzz a JOIN c_khxx b ON a.khbh = b.khbh", True),
        ("WITH t AS (SELECT khbh FROM c_khxx) SELECT * FROM t", True),
        ("SELECT * FROM (SELECT khbh FROM c_khxx) x", True),
        ("SELECT COUNT(*) FROM c_khxx", False),
        ("SELECT a.khbh, COUNT(*) AS n FROM c_khxx a GROUP BY a.khbh", False),
        ("SELECT khbh, khmc FROM c_khxx", False),
        ("SELECT 1", False),
        ("SELECT 1; SELECT * FROM c_khxx", True),
        ("SELECT 1; SELECT khbh FROM c_khxx", False),
        ("", False),
    ],
)
def test_has_select_star_boundaries(sql, expected):
    assert example_admin._has_select_star(sql) is expected  # noqa: SLF001 - 纯函数白盒测试

