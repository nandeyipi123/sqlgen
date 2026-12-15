"""M33 P0 修复测试（3 处）：

1. `system_service.get_stats`：successRate 把 `SCHEMA_OK` 计入成功；传 ds_id 时按会话所属知识库过滤；
2. `datasource_service.create_business_engine`：connect_args 补 `read_timeout`；
3. `api/chat.py::verify_message`：按会话 ds_id 取档位并传给验证器；SCHEMA 档位走 EXPLAIN → `SCHEMA_OK`。
"""

from types import SimpleNamespace

import pytest
from sqlalchemy import delete, func, select

from app.api import chat
from app.core.config import settings
from app.core.db import PlatformSession
from app.core.time_utils import today_start
from app.models import ChatMessage, ChatSession
from app.services import datasource_service, system_service
from app.services.exec_verifier import ExecResult

P0_OPERATOR = "M33P0测试员"


# ===========================================================================
# 1) get_stats：successRate 含 SCHEMA_OK + ds 归属过滤
# ===========================================================================
def _today_exec_counts(ds_id: int) -> tuple[int, int]:
    """当天该库 assistant 消息：总试跑数（exec_status 非空）与成功数（OK + SCHEMA_OK）。"""
    start = today_start()
    with PlatformSession() as db:
        base = (
            select(func.count(ChatMessage.id))
            .join(ChatSession, ChatMessage.session_id == ChatSession.id)
            .where(
                ChatMessage.role == "ASSISTANT",
                ChatMessage.created_at >= start,
                ChatMessage.exec_status.is_not(None),
                ChatSession.ds_id == ds_id,
            )
        )
        total = int(db.execute(base).scalar_one())
        ok = int(
            db.execute(
                base.where(ChatMessage.exec_status.in_(("OK", "SCHEMA_OK")))
            ).scalar_one()
        )
    return total, ok


def _delete_sessions(session_ids: list[int]) -> None:
    if not session_ids:
        return
    with PlatformSession() as db:
        db.execute(delete(ChatMessage).where(ChatMessage.session_id.in_(session_ids)))
        db.execute(delete(ChatSession).where(ChatSession.id.in_(session_ids)))
        db.commit()


def test_stats_success_rate_counts_schema_ok_and_scopes_by_ds():
    base2 = _today_exec_counts(2)
    base1 = _today_exec_counts(1)
    session_ids: list[int] = []
    try:
        with PlatformSession() as db:
            session2 = ChatSession(
                title="M33P0-stat-ds2", operator_name=P0_OPERATOR, message_count=3, ds_id=2
            )
            session1 = ChatSession(
                title="M33P0-stat-ds1", operator_name=P0_OPERATOR, message_count=1, ds_id=1
            )
            db.add_all([session2, session1])
            db.flush()
            db.add_all(
                [
                    ChatMessage(
                        session_id=session2.id,
                        role="ASSISTANT",
                        operator_name=P0_OPERATOR,
                        sql_text="SELECT 1",
                        exec_status="SCHEMA_OK",
                        elapsed_ms=10,
                    ),
                    ChatMessage(
                        session_id=session2.id,
                        role="ASSISTANT",
                        operator_name=P0_OPERATOR,
                        sql_text="SELECT 2",
                        exec_status="OK",
                        elapsed_ms=10,
                    ),
                    ChatMessage(
                        session_id=session2.id,
                        role="ASSISTANT",
                        operator_name=P0_OPERATOR,
                        sql_text="SELECT 3",
                        exec_status="ERROR",
                        exec_error="boom",
                        elapsed_ms=10,
                    ),
                    ChatMessage(
                        session_id=session1.id,
                        role="ASSISTANT",
                        operator_name=P0_OPERATOR,
                        sql_text="SELECT 4",
                        exec_status="OK",
                        elapsed_ms=10,
                    ),
                ]
            )
            db.commit()
            session_ids = [session2.id, session1.id]

        total2, ok2 = _today_exec_counts(2)
        total1, ok1 = _today_exec_counts(1)
        # 本次新增：ds2 三条（SCHEMA_OK / OK / ERROR）→ 成功 2 条；ds1 一条 OK
        assert total2 == base2[0] + 3 and ok2 == base2[1] + 2
        assert total1 == base1[0] + 1 and ok1 == base1[1] + 1

        stats2 = system_service.get_stats(ds_id=2)
        stats1 = system_service.get_stats(ds_id=1)
        assert stats2["successRate"] == pytest.approx(round(ok2 / total2 * 100, 2))
        assert stats1["successRate"] == pytest.approx(round(ok1 / total1 * 100, 2))
        # 关键点：ds2 的 SCHEMA_OK 计成功；且 ds2 的 3 条 / ds1 的 1 条不互相串库
        assert stats2["successRate"] > 0
        assert stats1["successRate"] > 0
        # 两库成功率不同（若串库两者会相等，除非巧合）：用本次新增直接验证分母已按库隔离
        assert (total2 - base2[0]) == 3 and (total1 - base1[0]) == 1

        # 不传 ds_id：口径仍含 SCHEMA_OK（全局成功数 ≥ SCHEMA_OK 新增）
        global_stats = system_service.get_stats()
        assert 0.0 <= global_stats["successRate"] <= 100.0
    finally:
        _delete_sessions(session_ids)


# ===========================================================================
# 2) datasource_service：业务库临时引擎补 read_timeout
# ===========================================================================
def test_business_connect_args_has_read_timeout(monkeypatch):
    args = datasource_service.business_connect_args()
    assert args["read_timeout"] == settings.db_ro_read_timeout
    assert args["connect_timeout"] == 5

    captured: dict = {}

    class _FakeEngine:
        pass

    def fake_create_engine(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return _FakeEngine()

    monkeypatch.setattr(datasource_service, "create_engine", fake_create_engine)
    fake_datasource = SimpleNamespace(
        jdbc_url="mysql+pymysql://sqlgen_ro@127.0.0.1:3306/demo_marketing",
        password_enc="unused",
    )
    engine = datasource_service.create_business_engine(
        fake_datasource, password_override="sqlgen_ro_2026"
    )
    assert isinstance(engine, _FakeEngine)
    assert captured["connect_args"]["read_timeout"] == settings.db_ro_read_timeout
    assert captured["connect_args"]["connect_timeout"] == 5
    assert captured["poolclass"].__name__ == "NullPool"


# ===========================================================================
# 3) verify_message：ds_id 透传 + SCHEMA 档位 EXPLAIN → SCHEMA_OK
# ===========================================================================
def _create_verify_pair(ds_id: int, sql: str, operator: str = P0_OPERATOR) -> tuple[int, int]:
    """造一条 USER + ASSISTANT(UNVERIFIED) 消息对，返回 (session_id, assistant_id)。"""
    with PlatformSession() as db:
        session = ChatSession(
            title="M33P0-verify", operator_name=operator, message_count=2, ds_id=ds_id
        )
        db.add(session)
        db.flush()
        user = ChatMessage(
            session_id=session.id, role="USER", operator_name=operator, question="M33P0手动验证问题"
        )
        assistant = ChatMessage(
            session_id=session.id,
            role="ASSISTANT",
            operator_name=operator,
            question="M33P0手动验证问题",
            sql_text=sql,
            exec_status="UNVERIFIED",
            elapsed_ms=5,
        )
        db.add_all([user, assistant])
        db.commit()
        return session.id, assistant.id


def _user_token(client, operator: str = P0_OPERATOR) -> dict:
    response = client.post(
        "/api/auth/login", json={"password": "sqlgen@2026", "operatorName": operator}
    )
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


def _message_row(message_id: int) -> ChatMessage:
    with PlatformSession() as db:
        row = db.get(ChatMessage, message_id)
        assert row is not None
        return row


def test_verify_message_passes_ds_id_and_uses_explain_for_schema(client, monkeypatch):
    """ds2（SCHEMA 档位）→ explain(sql, ds_id=2) → SCHEMA_OK；ds1（AUTO）→ verify(sql, ds_id=1) → OK。"""
    calls: list[tuple[str, str, int | None]] = []
    mode_calls: list[int | None] = []
    explain_result = {"ok": True, "error": None}

    def fake_exec_mode(ds_id=None):
        mode_calls.append(ds_id)
        return "SCHEMA" if ds_id == 2 else "AUTO"

    def fake_explain(sql, ds_id=None):
        calls.append(("explain", sql, ds_id))
        return ExecResult(
            ok=explain_result["ok"],
            error=explain_result["error"],
            elapsed_ms=1,
        )

    def fake_verify(sql, ds_id=None):
        calls.append(("verify", sql, ds_id))
        return ExecResult(
            ok=True,
            error=None,
            columns=["客户编号"],
            rows=[["001"]],
            row_count=7,
            row_count_capped=False,
            elapsed_ms=2,
        )

    monkeypatch.setattr(chat.orchestrator, "_exec_mode", fake_exec_mode)
    monkeypatch.setattr(chat, "explain", fake_explain)
    monkeypatch.setattr(chat, "verify", fake_verify)

    headers = _user_token(client)
    session_ids: list[int] = []
    try:
        # ---- ds2：SCHEMA 档位 → 只 EXPLAIN，成功记 SCHEMA_OK，不落行数/数据 ----
        sql_schema = "SELECT a.cons_no AS 户号 FROM m_c_cons a"
        s2, m2 = _create_verify_pair(ds_id=2, sql=sql_schema)
        session_ids.append(s2)
        body = client.post(f"/api/chat/messages/{m2}/verify", headers=headers).json()
        assert body["code"] == 0, body
        data = body["data"]
        assert data["execStatus"] == "SCHEMA_OK"
        assert data["rowCount"] is None
        assert data["columns"] == [] and data["rows"] == []
        assert data["rowCountCapped"] is False
        assert data["execError"] is None
        assert ("explain", sql_schema, 2) in calls
        assert not any(call[0] == "verify" for call in calls), "SCHEMA 档位不应真实试跑"
        row = _message_row(m2)
        assert row.exec_status == "SCHEMA_OK"
        assert row.row_count is None
        assert row.columns_json is None
        assert row.rows_preview is None
        assert row.exec_error is None

        # ---- ds1：AUTO 档位 → 真实试跑 verify(sql, ds_id=1)，落行数/数据 ----
        sql_auto = "SELECT b.khbh AS 户号 FROM c_khxx b"
        s1, m1 = _create_verify_pair(ds_id=1, sql=sql_auto)
        session_ids.append(s1)
        body = client.post(f"/api/chat/messages/{m1}/verify", headers=headers).json()
        assert body["code"] == 0, body
        data = body["data"]
        assert data["execStatus"] == "OK"
        assert data["rowCount"] == 7
        assert data["rowCountCapped"] is False
        assert data["columns"] == ["客户编号"]
        assert data["rows"] == [["001"]]
        assert ("verify", sql_auto, 1) in calls
        row = _message_row(m1)
        assert row.exec_status == "OK"
        assert row.row_count == 7
        assert row.columns_json == ["客户编号"]
        assert row.rows_preview == [["001"]]

        # 档位查询必须带会话 ds_id（2 和 1 都被查到）
        assert 2 in mode_calls and 1 in mode_calls

        # ---- ds2 SCHEMA 校验失败 → ERROR（错误落库，不返回数据）----
        explain_result["ok"] = False
        explain_result["error"] = "Unknown column 'x' in 'field list'"
        s3, m3 = _create_verify_pair(ds_id=2, sql="SELECT x FROM m_c_cons")
        session_ids.append(s3)
        body = client.post(f"/api/chat/messages/{m3}/verify", headers=headers).json()
        assert body["code"] == 0, body
        data = body["data"]
        assert data["execStatus"] == "ERROR"
        assert "Unknown column" in data["execError"]
        assert data["rowCount"] is None
        row = _message_row(m3)
        assert row.exec_status == "ERROR"
        assert "Unknown column" in (row.exec_error or "")
    finally:
        _delete_sessions(session_ids)


def test_verify_message_still_rejects_non_unverified_and_other_operator(client, monkeypatch):
    """原有守卫不变：非 UNVERIFIED 不能验证；别人的消息不能验证。"""
    monkeypatch.setattr(chat.orchestrator, "_exec_mode", lambda ds_id=None: "SCHEMA")
    session_ids: list[int] = []
    try:
        s1, m1 = _create_verify_pair(ds_id=2, sql="SELECT 1", operator=P0_OPERATOR)
        session_ids.append(s1)
        headers = _user_token(client, P0_OPERATOR)
        # 先正常验证成功（SCHEMA_OK）
        monkeypatch.setattr(chat, "explain", lambda sql, ds_id=None: ExecResult(ok=True))
        body = client.post(f"/api/chat/messages/{m1}/verify", headers=headers).json()
        assert body["code"] == 0 and body["data"]["execStatus"] == "SCHEMA_OK"
        # 重复验证 → 400「不是待验证状态」
        again = client.post(f"/api/chat/messages/{m1}/verify", headers=headers).json()
        assert again["code"] == 400
        # 其他操作员不能验证
        other_headers = _user_token(client, "M33P0另一人")
        other = client.post(f"/api/chat/messages/{m1}/verify", headers=other_headers).json()
        assert other["code"] == 400
        assert "消息不存在" in other["msg"]
    finally:
        _delete_sessions(session_ids)
