"""生成流水线测试：mock 大模型，跑通完整流程与修复分支。

真实环节：schema 召回、SQL 校验、只读试跑、消息落库。
假环节：只有大模型返回内容（避免测试花真钱、也不受网络影响）。
"""

import json

from sqlalchemy import func, select

from app.core.db import PlatformSession
from app.core.errors import BudgetExceededError
from app.models import ChatMessage, ChatSession
from app.services import orchestrator
from app.services.exec_verifier import ExecResult
from app.services.llm_client import LlmResult


def _json_sql(sql: str, **extra) -> str:
    """构造模型返回的 JSON 文本。"""
    data = {
        "sql": sql,
        "explain": "测试用解释",
        "assumptions": ["测试假设"],
        "tables": [],
        "confidence": 0.9,
    }
    data.update(extra)
    return json.dumps(data, ensure_ascii=False)


def _fake_llm(monkeypatch, contents: list[str]) -> list[dict]:
    """把大模型替换成按顺序返回固定内容的假实现，记录每次调用。"""
    calls: list[dict] = []

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        calls.append({"messages": messages, "call_type": call_type})
        index = min(len(calls) - 1, len(contents) - 1)
        return LlmResult(
            content=contents[index],
            prompt_tokens=100,
            completion_tokens=20,
            elapsed_ms=10,
            ok=True,
            model="fake-llm",
        )

    monkeypatch.setattr(orchestrator.llm_client, "chat", fake_chat)
    return calls


def _run(question: str, operator: str = "测试员", session_id: int | None = None):
    """跑一次流水线，收集事件。"""
    events = list(orchestrator.run(session_id, question, operator))
    stages = [event.data["stage"] for event in events if event.event == "stage"]
    result = next(
        (event.data["message"] for event in events if event.event == "result"),
        None,
    )
    errors = [event.data for event in events if event.event == "error"]
    returned_session_id = next(
        (
            event.data.get("sessionId")
            for event in events
            if event.data.get("sessionId") is not None
        ),
        None,
    )
    return events, stages, result, errors, returned_session_id


# ---------- 正常流程 ----------
def test_full_pipeline_success(knowledge_ready, set_exec_verify_mode, monkeypatch):
    set_exec_verify_mode("AUTO")
    _fake_llm(
        monkeypatch,
        [_json_sql("SELECT khbh, khmc FROM c_khxx LIMIT 5")],
    )

    events, stages, result, errors, session_id = _run("城东供电所客户清单（测试成功）")

    assert errors == []
    assert stages == ["RECALL", "GENERATING", "VALIDATING", "VERIFYING"]
    assert result is not None
    assert result["execStatus"] == "OK"
    assert result["rowCount"] == 5
    assert result["columns"] == ["khbh", "khmc"]
    assert result["rows"], "试跑成功必须有数据预览"
    assert result["repairRounds"] == 0
    assert result["elapsedMs"] >= 0
    assert result["tables"] == ["c_khxx"]
    assert result["rowCountCapped"] is False

    # 落库检查
    with PlatformSession() as db:
        message = db.get(ChatMessage, result["id"])
        assert message is not None
        assert message.exec_status == "OK"
        assert message.rows_preview
        session = db.get(ChatSession, session_id)
        assert session is not None
        assert session.message_count == 2  # USER + ASSISTANT
        assert session.title.startswith("城东供电所")


# ---------- 校验失败自动修复 ----------
def test_validation_failure_triggers_repair(knowledge_ready, set_exec_verify_mode, monkeypatch):
    set_exec_verify_mode("AUTO")
    calls = _fake_llm(
        monkeypatch,
        [
            _json_sql("SELECT dfje FROM c_ysdf"),  # 幻觉字段
            _json_sql("SELECT qfje FROM c_ysdf LIMIT 5"),  # 修复后
        ],
    )

    events, stages, result, errors, _ = _run("欠费金额测试（测试修复）")

    assert errors == []
    assert result is not None
    assert result["execStatus"] == "OK"
    assert result["repairRounds"] == 1
    assert "dfje" not in result["sql"]
    assert "qfje" in result["sql"]
    # 第二次调用必须是 REPAIR，且提示词里带失败原因
    assert calls[1]["call_type"] == "REPAIR"
    assert "没有通过校验" in calls[1]["messages"][0]["content"]


# ---------- 试跑失败自动修复 ----------
def test_exec_failure_triggers_repair(knowledge_ready, set_exec_verify_mode, monkeypatch):
    set_exec_verify_mode("AUTO")
    _fake_llm(
        monkeypatch,
        [
            _json_sql("SELECT khbh FROM c_khxx LIMIT 5"),
            _json_sql("SELECT khbh, khmc FROM c_khxx LIMIT 5"),
        ],
    )

    real_verify = orchestrator.verify
    verify_calls = {"count": 0}

    def fake_verify(sql: str, ds_id=None) -> ExecResult:
        verify_calls["count"] += 1
        if verify_calls["count"] == 1:
            return ExecResult(ok=False, error="Unknown column 'bad_col' in 'field list'")
        return real_verify(sql, ds_id=ds_id)

    monkeypatch.setattr(orchestrator, "verify", fake_verify)

    _, _, result, errors, _ = _run("试跑报错修复测试")

    assert errors == []
    assert result is not None
    assert result["execStatus"] == "OK"
    assert result["repairRounds"] == 1
    assert verify_calls["count"] == 2


# ---------- OFF / MANUAL 档位 ----------
def test_off_mode_skips_execution(knowledge_ready, set_exec_verify_mode, monkeypatch):
    set_exec_verify_mode("OFF")
    _fake_llm(monkeypatch, [_json_sql("SELECT khbh FROM c_khxx LIMIT 5")])

    def forbidden_verify(sql: str):
        raise AssertionError("OFF 档位不应访问业务库")

    monkeypatch.setattr(orchestrator, "verify", forbidden_verify)

    _, stages, result, errors, _ = _run("OFF 档位测试")

    assert errors == []
    assert "VERIFYING" not in stages
    assert result is not None
    assert result["execStatus"] == "SKIPPED"
    assert result["rowCount"] is None
    assert result["rows"] == []


def test_manual_mode_marks_unverified(knowledge_ready, set_exec_verify_mode, monkeypatch):
    set_exec_verify_mode("MANUAL")
    _fake_llm(monkeypatch, [_json_sql("SELECT khbh FROM c_khxx LIMIT 5")])

    def forbidden_verify(sql: str):
        raise AssertionError("MANUAL 档位不应自动访问业务库")

    monkeypatch.setattr(orchestrator, "verify", forbidden_verify)

    _, stages, result, errors, _ = _run("MANUAL 档位测试")

    assert errors == []
    assert "VERIFYING" not in stages
    assert result is not None
    assert result["execStatus"] == "UNVERIFIED"


# ---------- 预算拦截 ----------
def test_budget_exceeded_does_not_create_session(monkeypatch):
    def fake_ensure_budget() -> None:
        raise BudgetExceededError(2_000_000, 2_000_000)

    monkeypatch.setattr(orchestrator.llm_client, "ensure_budget", fake_ensure_budget)

    operator = "预算测试员-唯一"
    _, _, result, errors, _ = _run("预算拦截测试", operator=operator)

    assert result is None
    assert errors and errors[0]["code"] == 429

    with PlatformSession() as db:
        count = db.execute(
            select(func.count(ChatSession.id)).where(ChatSession.operator_name == operator)
        ).scalar_one()
    assert int(count) == 0, "超预算时不应创建会话"


# ---------- 多轮追问 ----------
def test_follow_up_uses_history(knowledge_ready, set_exec_verify_mode, monkeypatch):
    set_exec_verify_mode("OFF")
    calls = _fake_llm(
        monkeypatch,
        [
            _json_sql("SELECT khbh, khmc FROM c_khxx LIMIT 5"),
            _json_sql("SELECT khbh, khmc FROM c_khxx ORDER BY khbh DESC LIMIT 5"),
            _json_sql("SELECT khbh, khmc FROM c_khxx ORDER BY khbh DESC LIMIT 5"),
        ],
    )

    _, _, first_result, _, session_id = _run("第一轮问题（测试多轮）", operator="多轮测试员")
    assert first_result is not None and session_id is not None

    _, _, second_result, errors, _ = _run(
        "按客户编号倒序（测试多轮）", operator="多轮测试员", session_id=session_id
    )
    assert errors == []
    assert second_result is not None

    # 第二次 GENERATE 的消息里应带上第一轮的问答作为历史
    generate_messages = calls[1]["messages"]
    joined = " ".join(message["content"] for message in generate_messages)
    assert "第一轮问题（测试多轮）" in joined
    assert "SELECT khbh, khmc FROM c_khxx LIMIT 5" in joined


# ---------- O9：后置语义守卫 / 告警透出 / NULL 占位 ----------
def test_null_as_warnings_assumptions_and_result_fields(
    knowledge_ready, set_exec_verify_mode, monkeypatch
):
    set_exec_verify_mode("OFF")
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "OFF")
    _fake_llm(
        monkeypatch,
        [
            _json_sql(
                "SELECT cons_no AS 用户编号, cons_name AS 用户名称, NULL AS 电价名称 "
                "FROM m_c_cons WHERE org_no LIKE '5100102%' LIMIT 5"
            )
        ],
    )
    question = (
        "请查询组织编号 5100102 下所有用户，包括列：用户编号、用户名称、电价名称"
    )
    events = list(orchestrator.run(None, question, "O9测试员", persist=False, ds_id=2))
    result = next(event.data["message"] for event in events if event.event == "result")
    errors = [event.data for event in events if event.event == "error"]

    assert errors == []
    assert result["nullColumns"] == ["电价名称"]
    assert any("NULL 占位" in warning for warning in result["warnings"])
    assert "未找到【电价名称】对应字段，已用 NULL 占位" in result["assumptions"]
    assert result["sql"].startswith("SELECT cons_no")


def test_strict_guard_missing_column_triggers_format_repair(
    knowledge_ready, set_exec_verify_mode, monkeypatch
):
    set_exec_verify_mode("OFF")
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "OFF")
    calls = _fake_llm(
        monkeypatch,
        [
            _json_sql("SELECT cons_no AS 用户编号 FROM m_c_cons WHERE org_no LIKE '5100102%' LIMIT 5"),
            _json_sql(
                "SELECT cons_no AS 用户编号, cons_name AS 用户名称 "
                "FROM m_c_cons WHERE org_no LIKE '5100102%' LIMIT 5"
            ),
        ],
    )
    question = "请查询组织编号 5100102 下所有用户，包括列：用户编号、用户名称"
    events = list(orchestrator.run(None, question, "O9修复测试员", persist=False, ds_id=2))
    result = next(event.data["message"] for event in events if event.event == "result")
    errors = [event.data for event in events if event.event == "error"]

    assert errors == []
    assert result["sql"] == (
        "SELECT cons_no AS 用户编号, cons_name AS 用户名称 "
        "FROM m_c_cons WHERE org_no LIKE '5100102%' LIMIT 5"
    )
    assert [call["call_type"] for call in calls] == ["GENERATE", "REPAIR"]
    repair_text = " ".join(message["content"] for message in calls[1]["messages"])
    assert "缺少用户要求的输出列：用户名称" in repair_text
    assert result["warnings"] == []
    assert result["nullColumns"] == []


# ---------- O10：修复上下文 ----------
def test_call_repair_includes_initial_tables_glossary_example_and_full_fields(monkeypatch):
    import time

    captured: list[dict] = []

    def fake_call(messages, call_type, session_id, deadline):
        captured.append({"messages": messages, "call_type": call_type})
        return LlmResult(ok=False, error="stop", content="", elapsed_ms=1)

    monkeypatch.setattr(orchestrator, "_call_llm", fake_call)
    deadline = time.perf_counter() + 60
    orchestrator._call_repair(
        "查询用户欠费，包括列：用户编号、用户名称",
        "SELECT bad_col FROM m_c_cons",
        "Unknown column 'bad_col' in 'field list'",
        ["m_c_cons"],
        None,
        deadline,
        ds_id=2,
        initial_tables=["m_c_cons", "m_a_rcvbl_flow"],
        glossary_text="- 欠费：应收-实收",
        primary_example_text="问题：欠费清单\nSQL：SELECT cons_no FROM m_c_cons",
    )

    assert captured and captured[0]["call_type"] == "REPAIR"
    text = captured[0]["messages"][0]["content"]
    assert "### m_c_cons" in text and "### m_a_rcvbl_flow" in text
    # 全量已审核字段（即使不是首轮闭包字段）
    assert "cons_name" in text
    # DS2 修复模板可能用 {glossary}/{exampleHint} 占位符（不一定有「## 业务口径」标题）
    assert "欠费：应收-实收" in text
    assert "欠费清单" in text
    assert ("## 业务口径" in text) or ("业务口径" in text)
    assert orchestrator.prompt_builder._estimate_messages(captured[0]["messages"]) <= 12000


def test_aborted_stream_after_sql_marks_skipped_not_null(monkeypatch):
    """客户端在拿到 SQL 后、完成校验前断开 SSE，落库时不应留下 exec_status=NULL。"""
    saved: dict = {}

    monkeypatch.setattr(orchestrator.llm_client, "ensure_budget", lambda: None)
    monkeypatch.setattr(
        orchestrator,
        "_prepare_messages",
        lambda sid, q, op, ds_id=None: (101, 202, orchestrator.now_shanghai(), 2),
    )
    monkeypatch.setattr(orchestrator, "_load_history", lambda sid, mid: [])
    monkeypatch.setattr(
        orchestrator.prompt_builder,
        "build_generate_messages",
        lambda q, **kw: orchestrator.prompt_builder.PromptBuildResult(
            messages=[{"role": "user", "content": q}],
            schema_text="### m_c_cons\n- cons_no",
            glossary_text="",
            examples_text="",
        ),
    )
    monkeypatch.setattr(orchestrator.example_service, "increment_usage", lambda ids: None)
    monkeypatch.setattr(
        orchestrator,
        "_call_llm",
        lambda msgs, ct, sid, dl: LlmResult(
            ok=True,
            content=_json_sql("SELECT cons_no FROM m_c_cons"),
            prompt_tokens=10,
            completion_tokens=10,
            elapsed_ms=5,
        ),
    )

    def fake_save(mid, sid, q, state, elapsed_ms):
        saved.update(state)

    monkeypatch.setattr(orchestrator, "_save_assistant_message", fake_save)

    gen = orchestrator.run(None, "测试中途断开", "断连测试员", persist=True, ds_id=2)
    stages = []
    for event in gen:
        stages.append(event.data.get("stage"))
        if event.data.get("stage") == "VALIDATING":
            gen.close()
            break

    assert "VALIDATING" in stages
    assert saved.get("sql") == "SELECT cons_no FROM m_c_cons"
    assert saved.get("exec_status") == "SKIPPED"
    assert "连接中断" in (saved.get("exec_error") or "")
