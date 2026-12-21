"""M12 知识库隔离测试：6 个列表接口的 dsId 过滤 + 枚举/代码字典展示策略。"""

from sqlalchemy import delete, func, select

from app.core.db import PlatformSession
from app.models import ChatMessage, ChatSession


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def _user_headers(client, operator="M12测试员"):
    response = client.post(
        "/api/auth/login", json={"password": "sqlgen@2026", "operatorName": operator}
    )
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


def test_public_dict_isolation(client):
    headers = _user_headers(client)
    # 表列表：不传=默认库 ds1；ds2 至少 84（M18 从数仓补了表，具体数量会随维护变化，不写死）
    default_tables = client.get("/api/dict/tables", headers=headers).json()["data"]["list"]
    assert len(default_tables) == 9
    assert all(item["dsId"] == 1 for item in default_tables)

    epmp_tables = client.get("/api/dict/tables?dsId=2", headers=headers).json()["data"]["list"]
    assert len(epmp_tables) >= 84
    assert all(item["dsId"] == 2 for item in epmp_tables)

    # 表详情：ds2 的 m_c_cons
    epmp_columns = client.get(
        "/api/dict/tables/m_c_cons/columns?dsId=2", headers=headers
    ).json()["data"]
    assert epmp_columns["dsId"] == 2
    assert epmp_columns["columns"] and all(item["dsId"] == 2 for item in epmp_columns["columns"])

    # 跨表搜字段：只在 ds2 内搜（客户/应收；"欠费"是口径术语不是字段名）
    for keyword, prefix in (("客户", "m_c_"), ("应收", "m_a_rcvbl")):
        body = client.get(
            f"/api/dict/columns?keyword={keyword}&dsId=2&limit=100", headers=headers
        ).json()["data"]
        items = body["list"]
        assert items, keyword
        assert all(item["dsId"] == 2 for item in items)
        assert any(item["tableName"].startswith(prefix) for item in items), keyword

    # 未知 dsId → 400
    for path in ("/api/dict/tables?dsId=999", "/api/dict/columns?dsId=999", "/api/dict/tables/c_khxx/columns?dsId=999"):
        body = client.get(path, headers=headers).json()
        assert body["code"] == 400, (path, body)


def test_public_table_columns_missing_ds_id_gives_hint(client):
    """回归（用户缺陷）：前台查表字段不带 dsId 时落回默认库 ds1。

    真实事故：web/src/api/dict.ts 的 getDictTableColumns 没传 dsId，
    在「营销库」(ds2) 点任何一张表都弹「表 xxx 不存在」，但管理端能看到结构。
    接口本身没错，错的是前端参数；这里锁两头：
    - 不带 dsId 查 ds2 的表 → 400「不存在」且提示传 dsId（可排查）
    - 带 dsId=2 → 正常返回该库字段
    """
    headers = _user_headers(client, operator="dsId回归员")
    body = client.get("/api/dict/tables/m_c_cons/columns", headers=headers).json()
    assert body["code"] == 400, body
    assert "不存在" in body["msg"]
    assert "dsId" in body["msg"], "报错要提示可能是知识库不匹配"

    ok = client.get("/api/dict/tables/m_c_cons/columns?dsId=2", headers=headers).json()
    assert ok["code"] == 0, ok
    assert ok["data"]["dsId"] == 2
    assert ok["data"]["columns"] and all(item["dsId"] == 2 for item in ok["data"]["columns"])


def test_admin_examples_isolation(client):
    headers = _admin_headers(client)
    ds1 = client.get("/api/admin/examples?dsId=1&page=1&size=100", headers=headers).json()["data"]
    ds2 = client.get("/api/admin/examples?dsId=2&page=1&size=100", headers=headers).json()["data"]
    # 范例库会随人工/迁移持续新增，这里只断言隔离不变量（不写死会变化的条数）
    assert ds1["total"] >= 20
    assert ds2["total"] >= 47
    assert ds1["total"] != ds2["total"] or not ds2["list"]
    assert all(item["dsId"] == 1 for item in ds1["list"])
    assert all(item["dsId"] == 2 for item in ds2["list"])
    assert client.get("/api/admin/examples?dsId=999", headers=headers).json()["code"] == 400


def test_admin_enums_and_codes(client):
    headers = _admin_headers(client)
    # demo：字段枚举 28 条
    demo = client.get("/api/admin/enums?dsId=1", headers=headers).json()["data"]
    assert demo["source"] == "COLUMN_ENUM"
    assert demo["total"] == 28
    assert all(item["dsId"] == 1 for item in demo["list"])

    # epmp：t_column_enum 为空 → 自动切换为 t_code_dict（2243 条）
    epmp = client.get("/api/admin/enums?dsId=2", headers=headers).json()["data"]
    assert epmp["source"] == "CODE_DICT"
    assert epmp["total"] == 2243
    assert epmp["list"] and all(item["source"] == "CODE_DICT" for item in epmp["list"])

    # 专用代码字典接口：分页 + codeTypes 汇总
    codes = client.get(
        "/api/admin/codes?dsId=2&page=1&size=10", headers=headers
    ).json()["data"]
    assert codes["total"] == 2243
    assert len(codes["list"]) == 10
    assert len(codes["codeTypes"]) == 52
    assert codes["codeTypes"][0]["codeType"]

    meter = client.get(
        "/api/admin/codes?dsId=2&codeType=meterModelNo&size=5", headers=headers
    ).json()["data"]
    assert meter["total"] > 0
    assert all(item["codeType"] == "meterModelNo" for item in meter["list"])

    assert client.get("/api/admin/enums?dsId=999", headers=headers).json()["code"] == 400
    assert client.get("/api/admin/codes?dsId=999", headers=headers).json()["code"] == 400


def test_chat_sessions_and_logs_isolation(client):
    operator = "M12隔离员"
    with PlatformSession() as db:
        s1 = ChatSession(title="ds1会话", operator_name=operator, message_count=2, ds_id=1)
        s2 = ChatSession(title="ds2会话", operator_name=operator, message_count=2, ds_id=2)
        db.add_all([s1, s2])
        db.flush()
        for session in (s1, s2):
            db.add(
                ChatMessage(
                    session_id=session.id, role="USER", operator_name=operator,
                    question="测试问题", exec_status=None,
                )
            )
            db.add(
                ChatMessage(
                    session_id=session.id, role="ASSISTANT", operator_name=operator,
                    question="测试问题", sql_text="SELECT 1", exec_status="OK", row_count=1,
                )
            )
        db.commit()
        s1_id, s2_id = s1.id, s2.id
    try:
        headers = _user_headers(client, operator)
        # 不传 = 默认库 ds1
        default_sessions = client.get("/api/chat/sessions", headers=headers).json()["data"]["list"]
        assert default_sessions and all(item["knowledgeBaseId"] == 1 for item in default_sessions)
        # knowledgeBaseId=2 只返回 ds2
        epmp_sessions = client.get(
            "/api/chat/sessions?knowledgeBaseId=2", headers=headers
        ).json()["data"]["list"]
        assert [item["id"] for item in epmp_sessions] == [s2_id]
        assert client.get("/api/chat/sessions?knowledgeBaseId=999", headers=headers).json()["code"] == 400

        admin = _admin_headers(client)
        ds2_logs = client.get(
            "/api/admin/logs/chat?dsId=2&size=100", headers=admin
        ).json()["data"]["list"]
        assert ds2_logs and all(item["knowledgeBaseId"] == 2 for item in ds2_logs)
        ds1_logs = client.get(
            "/api/admin/logs/chat?dsId=1&size=100", headers=admin
        ).json()["data"]["list"]
        assert ds1_logs and all(item["knowledgeBaseId"] == 1 for item in ds1_logs)
        assert client.get("/api/admin/logs/chat?dsId=999", headers=admin).json()["code"] == 400
    finally:
        with PlatformSession() as db:
            db.execute(delete(ChatMessage).where(ChatMessage.session_id.in_((s1_id, s2_id))))
            db.execute(delete(ChatSession).where(ChatSession.id.in_((s1_id, s2_id))))
            db.commit()
