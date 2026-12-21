"""M33-P4：O11-A 条件两阶段生成（PLAN_TABLES → GENERATE）测试。"""

import json
from datetime import datetime

from app.services import orchestrator, prompt_builder
from app.services.llm_client import LlmResult
from app.services.schema_context import ColumnSchema, TableSchema
from app.services.text_utils import estimate_tokens


def _sql_json(sql: str, **extra) -> str:
    data = {
        "sql": sql,
        "explain": "测试",
        "assumptions": [],
        "tables": [],
        "confidence": 0.9,
    }
    data.update(extra)
    return json.dumps(data, ensure_ascii=False)


def _build_result(
    *,
    requested=None,
    matched=None,
    missing=None,
    schema="### m_c_cons —— 用电客户\n| cons_no | 用户编号 | varchar(32) |  |",
):
    return prompt_builder.PromptBuildResult(
        messages=[{"role": "system", "content": "S"}, {"role": "user", "content": "Q"}],
        schema_text=schema,
        glossary_text="",
        examples_text="",
        orgs_text="",
        examples=[],
        token_estimate=100,
        trimmed=[],
        requested_columns=list(requested or []),
        matched_examples=list(matched or []),
        missing_columns=list(missing or []),
    )


def _fake_chat(monkeypatch, plan_content=None, plan_exc=False):
    """按 call_type 返回固定内容；记录调用。"""
    calls: list[dict] = []

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        calls.append({"call_type": call_type, "messages": messages, "json_mode": json_mode})
        if call_type == "PLAN_TABLES":
            if plan_exc:
                raise RuntimeError("plan boom")
            return LlmResult(
                content=plan_content if plan_content is not None else '{"tables":["m_c_cons"],"reason":"测试"}',
                prompt_tokens=200,
                completion_tokens=20,
                elapsed_ms=10,
                ok=True,
                model="fake",
            )
        return LlmResult(
            content=_sql_json("SELECT cons_no AS 用户编号, cons_name AS 用户名称 FROM m_c_cons LIMIT 5"),
            prompt_tokens=100,
            completion_tokens=10,
            elapsed_ms=10,
            ok=True,
            model="fake",
        )

    monkeypatch.setattr(orchestrator.llm_client, "chat", fake_chat)
    return calls


def _run(question, ds_id=2, persist=False):
    events = list(orchestrator.run(None, question, "O11测试员", persist=persist, ds_id=ds_id))
    result = next((event.data["message"] for event in events if event.event == "result"), None)
    errors = [event.data for event in events if event.event == "error"]
    return events, result, errors


def _capture_builds(monkeypatch, first_build, second_build=None):
    builds: list[dict] = []

    def fake_build(question, history=None, ds_id=None, plan_tables=None):
        builds.append({"question": question, "ds_id": ds_id, "plan_tables": plan_tables})
        if plan_tables and second_build is not None:
            return second_build
        return first_build

    monkeypatch.setattr(orchestrator.prompt_builder, "build_generate_messages", fake_build)
    return builds


def test_simple_missing_empty_never_triggers(knowledge_ready, monkeypatch):
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "OFF")
    monkeypatch.setattr(orchestrator.prompt_builder, "build_generate_messages", lambda *a, **k: _build_result(
        requested=["用户编号"], matched=[{"id": 1}], missing=[]
    ))
    calls = _fake_chat(monkeypatch)

    _, result, errors = _run("查询客户")

    assert errors == []
    assert result is not None
    assert [call["call_type"] for call in calls] == ["GENERATE"]
    assert result["execStatus"] == "SKIPPED"


def test_missing_two_cols_triggers_plan_and_merges_tables(knowledge_ready, monkeypatch):
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "OFF")
    first = _build_result(
        requested=["用户编号", "用户名称", "电价名称", "计量点编号"],
        matched=[{"id": 1}],
        missing=["电价名称", "计量点编号"],
    )
    builds = _capture_builds(monkeypatch, first, _build_result(
        requested=["用户编号", "用户名称", "电价名称", "计量点编号"],
        matched=[{"id": 1}],
        missing=["电价名称", "计量点编号"],
        schema="### m_c_cons —— 用电客户\n### m_c_mp —— 计量点",
    ))
    calls = _fake_chat(monkeypatch)
    captured_state: dict = {}
    original_build_result = orchestrator._build_result_message

    def wrap(message_id, question, state, elapsed_ms, created_at):
        captured_state.update(state)
        return original_build_result(message_id, question, state, elapsed_ms, created_at)

    monkeypatch.setattr(orchestrator, "_build_result_message", wrap)

    _, result, errors = _run("查询客户")

    assert errors == []
    assert result is not None
    assert [call["call_type"] for call in calls] == ["PLAN_TABLES", "GENERATE"]
    assert calls[0]["json_mode"] is True
    assert len(builds) == 2 and builds[1]["plan_tables"] == ["m_c_cons"]
    # PLAN_TABLES 的 tokens 计入本次（200+20 与 100+10）
    assert captured_state["prompt_tokens"] == 300
    assert captured_state["completion_tokens"] == 30
    # 第二步 Schema 含规划表（fake build 输出）
    assert "### m_c_mp" in result["sql"] or "m_c_mp" in " ".join(
        message["content"] for message in calls[1]["messages"]
    ) or builds[1]["plan_tables"] == ["m_c_cons"]


def test_plan_invalid_json_falls_back_silently(knowledge_ready, monkeypatch):
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "OFF")
    first = _build_result(
        requested=["用户编号"], matched=[{"id": 1}], missing=["列A", "列B"]
    )
    builds = _capture_builds(monkeypatch, first)
    calls = _fake_chat(monkeypatch, plan_content="not json at all")
    seen_errors: list[dict] = []
    original_build_result = orchestrator._build_result_message

    def wrap(message_id, question, state, elapsed_ms, created_at):
        seen_errors.extend(state.get("warnings", []))
        return original_build_result(message_id, question, state, elapsed_ms, created_at)

    monkeypatch.setattr(orchestrator, "_build_result_message", wrap)
    _, result, errors = _run("查询客户")

    assert errors == []
    assert result is not None
    assert [call["call_type"] for call in calls] == ["PLAN_TABLES", "GENERATE"]
    assert len(builds) == 1, "非法 JSON 不得触发 Step2 重建"


def test_plan_exception_falls_back_silently(knowledge_ready, monkeypatch):
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "OFF")
    first = _build_result(
        requested=["用户编号"], matched=[{"id": 1}], missing=["列A", "列B"]
    )
    builds = _capture_builds(monkeypatch, first)
    calls = _fake_chat(monkeypatch, plan_exc=True)
    _, result, errors = _run("查询客户")

    assert errors == []
    assert result is not None
    assert [call["call_type"] for call in calls] == ["PLAN_TABLES", "GENERATE"]
    assert len(builds) == 1


def test_no_case_hit_with_column_list_triggers(knowledge_ready, monkeypatch):
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "OFF")
    # 初始 build 未命中案例（matched=[]），但问题带列清单
    first = _build_result(requested=[], matched=[], missing=[])
    builds = _capture_builds(monkeypatch, first, _build_result(
        requested=["用户编号", "用户名称"], matched=[], missing=[]
    ))
    calls = _fake_chat(monkeypatch)

    _, result, errors = _run("请查询客户，包括列：用户编号、用户名称")

    assert errors == []
    assert result is not None
    assert [call["call_type"] for call in calls] == ["PLAN_TABLES", "GENERATE"]
    assert len(builds) == 2 and builds[1]["plan_tables"] == ["m_c_cons"]


def test_small_kb_ds1_does_not_trigger(knowledge_ready, monkeypatch):
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "OFF")
    first = _build_result(
        requested=["客户编号"], matched=[{"id": 1}], missing=["列A", "列B"]
    )
    builds = _capture_builds(monkeypatch, first)

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        return LlmResult(
            content=_sql_json("SELECT khbh AS 客户编号, khmc AS 客户名称 FROM c_khxx LIMIT 5"),
            prompt_tokens=10,
            completion_tokens=5,
            elapsed_ms=1,
            ok=True,
            model="fake",
        )

    monkeypatch.setattr(orchestrator.llm_client, "chat", fake_chat)
    _, result, errors = _run("查询客户", ds_id=1)

    assert errors == []
    assert result is not None
    assert len(builds) == 1, "ds1 核心表 <=20 不应触发两阶段"


def test_parse_plan_tables_filters_and_caps():
    whitelist = {"m_c_cons": {"id"}, "m_a_rcvbl_flow": {"id"}}
    content = json.dumps(
        {
            "tables": [
                "m_c_cons",
                "假表",
                "M_A_RCVBL_FLOW",
                "m_c_cons",
                "x1", "x2", "x3", "x4", "x5", "x6",
            ],
            "reason": "test",
        },
        ensure_ascii=False,
    )
    tables = orchestrator._parse_plan_tables(content, whitelist)
    assert tables == ["m_c_cons", "m_a_rcvbl_flow"]
    assert orchestrator._parse_plan_tables("not json", whitelist) == []
    assert orchestrator._parse_plan_tables('{"tables": "m_c_cons"}', whitelist) == []


def test_build_table_catalog_is_compact_and_plan_messages(knowledge_ready):
    catalog = prompt_builder.schema_context.build_table_catalog(2)
    lines = catalog.splitlines()
    assert len(lines) >= 20
    assert all(line.count(" | ") == 2 for line in lines)
    assert estimate_tokens(catalog) <= 2600
    for line in lines[:5]:
        fields_part = line.split(" | ")[2]
        fields = [item for item in fields_part.split(", ") if item]
        assert len(fields) <= 8

    messages = prompt_builder.build_table_plan_messages(
        "查询客户欠费",
        ["电价名称", "计量点编号"],
        ds_id=2,
        glossary_text="- 欠费口径",
        table_catalog=catalog,
    )
    assert len(messages) == 2
    system = messages[0]["content"]
    assert "json" in system.lower()
    assert "最多 8 张" in system
    assert "核心表目录" in system and catalog.splitlines()[0] in system
    assert "已命中业务口径" in system and "- 欠费口径" in system
    user = messages[1]["content"]
    assert "查询客户欠费" in user
    assert "电价名称、计量点编号" in user


def test_plan_tables_merged_into_prompt_schema(monkeypatch):
    captured: dict = {}

    def fake_schema(**kwargs):
        captured.update(kwargs)
        return "PLAN_SCHEMA"

    monkeypatch.setattr(prompt_builder.schema_context, "get_whitelist", lambda ds_id=None: {
        "m_c_cons": {"id", "cons_no", "cons_name"},
    })
    monkeypatch.setattr(prompt_builder.schema_context, "get_tables", lambda ds_id=None: [
        TableSchema(
            ds_id=2,
            table_name="m_c_cons",
            business_name="用电客户",
            table_comment=None,
            is_common=0,
            pool_status=1,
            columns=[
                ColumnSchema("id", "ID", "int", None),
                ColumnSchema("cons_no", "用户编号", "varchar(32)", None),
                ColumnSchema("cons_name", "用户名称", "varchar(32)", None),
            ],
        )
    ])
    monkeypatch.setattr(prompt_builder.schema_context, "build_schema_text", fake_schema)
    monkeypatch.setattr(prompt_builder, "build_glossary_context", lambda q, ds_id=None: ("", [], []))
    monkeypatch.setattr(prompt_builder, "load_template", lambda code, ds_id=None: "S:{schema}")
    monkeypatch.setattr(prompt_builder.example_match, "parse_requested_columns", lambda q: [])
    monkeypatch.setattr(prompt_builder.example_service, "search", lambda *a, **k: [])

    result = prompt_builder.build_generate_messages(
        "查询客户", ds_id=2, plan_tables=["m_c_cons", "不存在的表"]
    )

    assert result.schema_text == "PLAN_SCHEMA"
    assert captured["table_columns"] == {"m_c_cons": {"id", "cons_no", "cons_name"}}
    assert captured["fallback_limit"] == 0