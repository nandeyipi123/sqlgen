"""M33 验收缺陷定点修复测试（O2/O4/O5/O7/O9/O10/O11）。

覆盖：
1. example_match：sqlglot 30.x `from_` 作用域 + sql_tables 交集兜底 + 列清单尾部指令截断；
2. join_graph：dsSchemas 多库名 + 打包副本路径回退 + table_names 兜底 + 构建输出 dsSchemas；
3. clean_epmp_noise：ac_user 中文名去除「用电客户」；
4. schema_context：m_p_code 常驻字段 p_code + 非案例模式 JOIN 图谱接入；
5. sql_guard / orchestrator：多组织编号提取、动态缺号报错、cons_name LIKE 不误杀、
   NULL assumptions 去重、前端 warnings 过滤 LIMIT 噪音；
6. orchestrator / prompt_builder：Step2 同步修复上下文 + plan_columns 强制 fallback_limit=0。
"""

import json
from pathlib import Path

import pytest

from app.core.config import settings
from app.services import example_match, join_graph, orchestrator, prompt_builder, sql_guard
from app.services.example_match import MatchedExample, MatchResult, parse_requested_columns
from app.services.example_match import extract_referenced_columns
from app.services.llm_client import LlmResult
from app.services.schema_context import (
    ColumnSchema,
    KbSnapshot,
    SchemaContext,
    TableSchema,
)
from app.tools import build_join_graph as graph_builder

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GRAPH_PATH = PROJECT_ROOT / "seed" / "epmp" / "join-graph.json"


# ===========================================================================
# 1. example_match.py
# ===========================================================================
def _match_table(name: str, columns: list[str], ds_id: int = 1) -> TableSchema:
    return TableSchema(
        ds_id=ds_id,
        table_name=name,
        business_name=name,
        table_comment=None,
        is_common=0,
        pool_status=1,
        columns=[
            ColumnSchema(
                column_name=column,
                business_name=column,
                data_type="varchar(32)",
                column_comment=None,
            )
            for column in columns
        ],
    )


def test_extract_referenced_columns_no_global_table_blowup(monkeypatch):
    """单表无前缀字段只归属当前 SQL 的表，不把全库同名字段的表全拉进来。"""
    tables = [_match_table("m_c_cons", ["id", "cons_no", "cons_name", "org_no"])]
    tables += [
        _match_table(f"noise_{index:02d}", ["id", "cons_no"])
        for index in range(20)
    ]
    snapshot = KbSnapshot(
        ds_id=1,
        name="测试库",
        display_name="测试库",
        db_schema="test_db",
        enabled=True,
        is_default=True,
        sort_no=0,
        tables=tables,
    )
    monkeypatch.setattr(
        example_match.schema_context, "get_snapshot", lambda ds_id=None: snapshot
    )
    refs = extract_referenced_columns("SELECT cons_no FROM m_c_cons", ds_id=1)
    assert set(refs) == {"m_c_cons"}
    assert {"id", "cons_no"} <= refs["m_c_cons"]


def test_extract_referenced_columns_scope_uses_from_underscore(monkeypatch):
    """sqlglot 30.x 的 from_ 键：子查询内无前缀字段只归当前子查询的表。"""
    snapshot = KbSnapshot(
        ds_id=1,
        name="测试库",
        display_name="测试库",
        db_schema="test_db",
        enabled=True,
        is_default=True,
        sort_no=0,
        tables=[
            _match_table("t1", ["id", "x"]),
            _match_table("t2", ["id", "x"]),
        ],
    )
    monkeypatch.setattr(
        example_match.schema_context, "get_snapshot", lambda ds_id=None: snapshot
    )
    sql = "SELECT t1.id FROM t1 WHERE t1.id IN (SELECT x FROM t2)"
    refs = extract_referenced_columns(sql, ds_id=1)
    assert set(refs) == {"t1", "t2"}
    assert refs["t1"] == {"id"}
    assert refs["t2"] == {"id", "x"}


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("包括列：户号、户名，SQL请加LIMIT 5", ["户号", "户名"]),
        ("包括列：户号、户名，请加 LIMIT 5", ["户号", "户名"]),
        ("包括列：户号、户名，加LIMIT 5", ["户号", "户名"]),
        ("包括列：户号、户名，只返回前5条", ["户号", "户名"]),
        ("包括列：户号、户名，仅返回前5条", ["户号", "户名"]),
        ("包括列：户号、户名，最多返回前5条", ["户号", "户名"]),
        ("包括列：户号、户名，限制10条", ["户号", "户名"]),
        ("包括列：户号、户名，前 5 条", ["户号", "户名"]),
        ("包括列：户号、户名，按欠费降序", ["户号", "户名"]),
        ("包括列：户号、户名，按欠费升序排列", ["户号", "户名"]),
    ],
)
def test_parse_requested_columns_truncates_trailing_instruction(question, expected):
    assert parse_requested_columns(question) == expected


# ===========================================================================
# 2. join_graph.py / build_join_graph.py（路径回退 + dsSchemas）
# ===========================================================================
def test_join_graph_matches_ds_schemas_and_packaged_fallback(monkeypatch):
    join_graph.clear_cache()
    try:
        assert join_graph.get_graph("epmp_mock") is not None
        assert join_graph.get_graph("epmp") is not None
        assert join_graph.get_graph("EPMP") is not None
        # 未命中 dsSchemas 时，表集合含核心表且非 demo_marketing → 允许匹配
        assert (
            join_graph.get_graph(
                "prod_real_db", table_names=["m_c_cons", "m_p_code", "other"]
            )
            is not None
        )
        assert (
            join_graph.get_graph(
                "demo_marketing", table_names=["m_c_cons", "m_p_code"]
            )
            is None
        )
        assert join_graph.get_graph("other_db", table_names=["m_c_cons"]) is None
        assert join_graph.get_graph("other_db", table_names=["m_c_cons", "m_p_code"]) is not None

        # 容器内 seed 不存在时回退到随 app 打包的副本
        assert join_graph.PACKAGED_GRAPH_PATH.exists()
        assert (
            join_graph.PACKAGED_GRAPH_PATH.read_text(encoding="utf-8")
            == GRAPH_PATH.read_text(encoding="utf-8")
        )
        monkeypatch.setattr(
            join_graph, "DEFAULT_GRAPH_PATH", Path("/nonexistent/seed/join-graph.json")
        )
        join_graph.clear_cache()
        fallback = join_graph.get_graph("epmp_mock")
        assert fallback is not None and fallback.ds_schemas == {"epmp_mock", "epmp"}
    finally:
        join_graph.clear_cache()


def test_join_graph_ds_schemas_and_builder_output(tmp_path):
    graph_path = tmp_path / "g.json"
    graph_path.write_text(
        json.dumps(
            {
                "dsSchema": "legacy_db",
                "dsSchemas": ["legacy_db", "prod_db"],
                "relations": [
                    {
                        "leftTable": "a",
                        "rightTable": "b",
                        "on": "a.id = b.a_id",
                        "cardinality": "N:1",
                        "support": 1,
                        "keys": [{"left": "id", "right": "a_id"}],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    join_graph.clear_cache()
    try:
        assert join_graph.get_graph("prod_db", path=graph_path) is not None
        assert join_graph.get_graph("legacy_db", path=graph_path) is not None
        assert join_graph.get_graph("missing_db", path=graph_path) is None
    finally:
        join_graph.clear_cache()

    committed = json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
    assert committed["dsSchema"] == "epmp_mock"
    assert committed["dsSchemas"] == ["epmp_mock", "epmp"]
    graph = graph_builder.build_graph(
        [],
        core_tables={"t1", "t2"},
        reviewed_columns={"t1": {"id"}, "t2": {"t1_id"}},
        manual_rules=[
            {"leftTable": "t1", "rightTable": "t2", "on": "t1.id = t2.t1_id"}
        ],
    )
    assert graph["dsSchemas"] == ["epmp_mock", "epmp"]


# ===========================================================================
# 3. clean_epmp_noise.py 中文名
# ===========================================================================
def test_clean_epmp_noise_name_has_no_customer_words():
    from app.tools import clean_epmp_noise as o2

    assert o2.AC_USER_NAME == "系统操作员/收费员表"
    assert not any(word in o2.AC_USER_NAME for word in ("用户", "客户", "用电"))
    sql = o2.build_sql()
    assert "'系统操作员/收费员表'" in sql
    assert "系统操作员/收费员表（非用电客户）" not in sql


# ===========================================================================
# 4. schema_context.py
# ===========================================================================
def test_pinned_m_p_code_uses_p_code_not_p_value():
    from app.services.schema_context import PINNED_DICT_TABLES

    assert PINNED_DICT_TABLES["m_p_code"] == {"code_type", "value", "name", "p_code"}


def _schema_context_for(tables: list[TableSchema], ds_id: int = 2) -> SchemaContext:
    snapshot = KbSnapshot(
        ds_id=ds_id,
        name="测试库",
        display_name="测试库",
        db_schema="epmp_mock",
        enabled=True,
        is_default=True,
        sort_no=0,
        tables=tables,
        whitelist={
            table.table_name: {column.column_name for column in table.columns}
            for table in tables
            if table.pool_status == 1
        },
        table_order={table.table_name.lower(): index for index, table in enumerate(tables)},
    )
    context = SchemaContext()
    context._snapshots = {ds_id: snapshot}  # noqa: SLF001
    context._default_ds_id = ds_id  # noqa: SLF001
    context._loaded = True  # noqa: SLF001
    return context


def test_schema_non_case_branch_applies_join_graph(monkeypatch):
    fillers = [
        _match_table(f"t_fill_{index}", ["id", "v"], ds_id=2)
        for index in range(41)
    ]
    tables = fillers + [
        _match_table("m_c_mp", ["id", "cons_id", "tg_id"], ds_id=2),
        _match_table("m_c_meter", ["id", "extra_col"], ds_id=2),
        _match_table("m_c_meter_mp_rela", ["id", "mp_id", "meter_id", "extra_rela"], ds_id=2),
    ]
    context = _schema_context_for(tables)
    calls: list[dict] = []

    def fake_apply(table_columns, ds_id=None):
        calls.append({"table_columns": table_columns, "ds_id": ds_id})
        output = {name: set(columns) for name, columns in table_columns.items()}
        output["m_c_meter_mp_rela"] = {"mp_id", "meter_id"}
        markdown = "## 表关联关系（JOIN 必须严格遵循，禁止臆造关联键）\n- m_c_mp.id = m_c_meter_mp_rela.mp_id"
        return output, markdown, [{"bridge": True}]

    monkeypatch.setattr(context, "apply_join_graph", fake_apply)
    text = context.build_schema_text(
        ds_id=2, question="查询计量点和电能表"
    )
    assert calls and len(calls) == 1
    assert "### m_c_meter_mp_rela" in text
    assert "| mp_id |" in text and "| meter_id |" in text
    assert "| extra_rela |" not in text
    assert "## 表关联关系" in text
    # 关系段附在 schema 末尾
    assert text.rindex("## 表关联关系") > text.rindex("### ")

    # 显式 table_names 时走原逻辑，不额外接图谱
    calls.clear()
    context.build_schema_text(
        ds_id=2, table_names=["m_c_mp", "m_c_meter"], question="查询计量点和电能表"
    )
    assert calls == []

    # 开关关闭时不接图谱
    calls.clear()
    monkeypatch.setattr(settings, "join_graph_enabled", False)
    context.build_schema_text(ds_id=2, question="查询计量点和电能表")
    assert calls == []


# ===========================================================================
# 5. sql_guard.py / orchestrator.py
# ===========================================================================
def test_extract_org_nos_variants_and_dedupe():
    assert sql_guard.extract_org_nos("查询组织编号为 5100150 的正常用电客户前10条") == ["5100150"]
    assert sql_guard.extract_org_nos("组织编号：5100150") == ["5100150"]
    assert sql_guard.extract_org_nos("组织编号为 5100120 或 5100108") == ["5100120", "5100108"]
    assert sql_guard.extract_org_nos("组织编号为 5100120、5100108和5100105") == [
        "5100120",
        "5100108",
        "5100105",
    ]
    assert sql_guard.extract_org_nos("组织编号 5100120, 5100108") == ["5100120", "5100108"]
    assert sql_guard.extract_org_nos("组织编号 5100120、5100120和5100108") == [
        "5100120",
        "5100108",
    ]
    assert sql_guard.extract_org_nos("没有组织编号") == []


O9_WHITELIST = {
    "m_c_cons": {"id", "cons_no", "cons_name", "org_no"},
    "ac_org": {"id", "name"},
}


def test_strict_guard_missing_org_lists_exact_numbers():
    question = "查询组织编号为 5100120 或 5100108 的客户，包括列：用户编号、用户名称"
    sql = (
        "SELECT cons_no AS 用户编号, cons_name AS 用户名称 "
        "FROM m_c_cons WHERE org_no LIKE '5100120%' LIMIT 5"
    )
    # 5100120 已覆盖，只报缺失的 5100108 且提示对应前缀
    result = sql_guard.check(
        sql,
        whitelist=O9_WHITELIST,
        question=question,
        requested_columns=["用户编号", "用户名称"],
        strict_standard=True,
        ds_id=2,
    )
    assert result.ok is False
    error = next(e for e in result.errors if "组织编号过滤条件" in e)
    assert "5100108" in error
    assert "org_no LIKE '5100108%'" in error
    assert "5100150" not in error
    assert "5100120" not in error


def test_strict_guard_cons_name_like_not_escalated_to_error():
    question = "查询组织编号 5100102 的客户，包括列：用户编号、用户名称"
    sql = (
        "SELECT cons_no AS 用户编号, cons_name AS 用户名称 "
        "FROM m_c_cons WHERE org_no LIKE '5100102%' AND cons_name LIKE '%测试%' LIMIT 5"
    )
    result = sql_guard.check(
        sql,
        whitelist=O9_WHITELIST,
        question=question,
        requested_columns=["用户编号", "用户名称"],
        strict_standard=True,
        ds_id=2,
    )
    assert result.ok is True
    assert not any("LIKE" in error for error in result.errors)
    assert any("LIKE" in warning for warning in result.warnings)


def test_strict_guard_org_name_like_still_escalates_to_error():
    question = "查询组织编号 5100102 的客户，包括列：用户编号、用户名称"
    sql = (
        "SELECT c.cons_no AS 用户编号, c.cons_name AS 用户名称 "
        "FROM m_c_cons c LEFT JOIN ac_org ON c.org_no = ac_org.id "
        "WHERE c.org_no LIKE '5100102%' AND ac_org.name LIKE '%永安%' LIMIT 5"
    )
    result = sql_guard.check(
        sql,
        whitelist=O9_WHITELIST,
        question=question,
        requested_columns=["用户编号", "用户名称"],
        strict_standard=True,
        ds_id=2,
    )
    assert result.ok is False
    assert any("单位名称 LIKE" in error for error in result.errors)


def test_merge_null_assumptions_skips_existing_null_note_case_insensitive():
    state = {
        "assumptions": ["电价名称暂无来源，已用 NULL 占位列占位"],
        "null_columns": ["电价名称"],
    }
    orchestrator._merge_null_assumptions(state)
    assert state["assumptions"] == ["电价名称暂无来源，已用 NULL 占位列占位"]

    state2 = {"assumptions": ["其他说明"], "null_columns": ["电价名称"]}
    orchestrator._merge_null_assumptions(state2)
    assert any("未找到【电价名称】对应字段" in item for item in state2["assumptions"])


def test_guard_with_state_filters_no_limit_warning(monkeypatch):
    captured: list[str] = []

    def fake_check(*args, **kwargs):
        captured.extend(["called"])
        return sql_guard.GuardResult(
            ok=True,
            warnings=[
                "SQL 未写 LIMIT，试跑时会外层包装 LIMIT（原 SQL 不修改）",
                "其他提示",
            ],
            sql="SELECT 1",
        )

    monkeypatch.setattr(orchestrator.sql_guard, "check", fake_check)
    monkeypatch.setattr(orchestrator.schema_context, "get_whitelist", lambda ds_id=None: {})
    state = {"sql": "SELECT 1", "assumptions": [], "null_columns": []}
    orchestrator._guard_with_state(state, "q", [], False, 1)
    assert captured == ["called"]
    assert state["warnings"] == ["其他提示"]


def test_sql_guard_itself_keeps_no_limit_warning():
    result = sql_guard.check(
        "SELECT cons_no FROM m_c_cons",
        whitelist=O9_WHITELIST,
    )
    assert any("SQL 未写 LIMIT" in warning for warning in result.warnings)


# ===========================================================================
# 6. orchestrator Step2 上下文同步 + prompt_builder fallback_limit
# ===========================================================================
def test_orchestrator_step2_updates_repair_context(knowledge_ready, monkeypatch):
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "OFF")
    monkeypatch.setattr(orchestrator.example_service, "increment_usage", lambda ids: None)

    def build_result(
        *,
        schema="### m_c_cons —— 用电客户",
        glossary="",
        examples=None,
        missing=None,
    ):
        return prompt_builder.PromptBuildResult(
            messages=[{"role": "system", "content": "S"}, {"role": "user", "content": "Q"}],
            schema_text=schema,
            glossary_text=glossary,
            examples_text="",
            examples=list(examples or []),
            token_estimate=100,
            matched_examples=[{"id": 1}],
            requested_columns=["用户编号", "用户名称"],
            missing_columns=list(missing or []),
        )

    first = build_result(
        glossary="OLD_GLOSSARY",
        missing=["列A", "列B"],
    )
    new_example = prompt_builder.ExampleHit(
        id=999,
        question="新范例问题",
        sql_text="SELECT 1",
        domain=None,
        tables=[],
        score=1.0,
    )
    second = build_result(
        schema="### m_c_cons —— 用电客户\n### m_a_rcvbl_flow —— 应收",
        glossary="NEW_GLOSSARY",
        examples=[new_example],
        missing=["列A", "列B"],
    )
    builds: list[dict] = []

    def fake_build(question, history=None, ds_id=None, plan_tables=None):
        builds.append({"plan_tables": plan_tables})
        return second if plan_tables else first

    monkeypatch.setattr(orchestrator.prompt_builder, "build_generate_messages", fake_build)

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        if call_type == "PLAN_TABLES":
            content = '{"tables":["m_c_cons"],"reason":"测试"}'
        else:
            content = json.dumps(
                {
                    "sql": "SELECT cons_no FROM m_c_cons LIMIT 1",
                    "explain": "测试",
                    "assumptions": [],
                    "tables": [],
                    "confidence": 0.9,
                },
                ensure_ascii=False,
            )
        return LlmResult(
            content=content,
            prompt_tokens=10,
            completion_tokens=5,
            elapsed_ms=1,
            ok=True,
            model="fake",
        )

    monkeypatch.setattr(orchestrator.llm_client, "chat", fake_chat)
    repair_kwargs: dict = {}

    def fake_repair(*args, **kwargs):
        repair_kwargs.update(kwargs)
        return (
            orchestrator._RepairResult(ok=False, parsed=None, error="stop"),
            LlmResult(ok=False, error="stop", content="", elapsed_ms=1),
        )

    monkeypatch.setattr(orchestrator, "_call_repair", fake_repair)
    events = list(
        orchestrator.run(
            None,
            "查询组织编号 5100150 的正常用户，包括列：用户编号、用户名称",
            "O10测试员",
            persist=False,
            ds_id=2,
        )
    )
    assert len(builds) == 2 and builds[1]["plan_tables"] == ["m_c_cons"]
    assert repair_kwargs["initial_tables"] == ["m_c_cons", "m_a_rcvbl_flow"]
    assert repair_kwargs["glossary_text"] == "NEW_GLOSSARY"
    assert "新范例问题" in repair_kwargs["primary_example_text"]
    assert any(event.event == "error" for event in events)


def test_prompt_builder_plan_columns_forces_zero_fallback_with_missing(monkeypatch):
    monkeypatch.setattr(prompt_builder.settings, "example_driven_schema", True)
    monkeypatch.setattr(
        prompt_builder.example_match,
        "parse_requested_columns",
        lambda question: ["用户编号", "欠费金额"],
    )
    monkeypatch.setattr(
        prompt_builder.example_match,
        "match_examples",
        lambda question, requested, ds_id=None: MatchResult(
            matched=[
                MatchedExample(
                    id=1,
                    question="范例",
                    sql_text="SELECT 1",
                    score=3.0,
                    covered=["用户编号"],
                    missing=["欠费金额"],
                    referenced={"m_c_cons": {"id", "cons_no"}},
                )
            ],
            missing_columns=["欠费金额"],
            requested_columns=requested,
        ),
    )
    monkeypatch.setattr(
        prompt_builder.example_service, "search", lambda *args, **kwargs: []
    )
    monkeypatch.setattr(
        prompt_builder,
        "build_glossary_context",
        lambda question, ds_id=None: ("（本次未命中业务口径）", [], []),
    )
    monkeypatch.setattr(
        prompt_builder, "load_template", lambda code, ds_id=None: "S:{schema}"
    )
    monkeypatch.setattr(
        prompt_builder.schema_context,
        "get_whitelist",
        lambda ds_id=None: {
            "m_c_cons": {"id", "cons_no", "cons_name"},
            "m_a_rcvbl_flow": {"id", "cons_no", "qfje", "org_no"},
        },
    )
    monkeypatch.setattr(
        prompt_builder.schema_context,
        "get_tables",
        lambda ds_id=None: [
            _match_table("m_c_cons", ["id", "cons_no", "cons_name"], ds_id=2),
            _match_table("m_a_rcvbl_flow", ["id", "cons_no", "qfje", "org_no"], ds_id=2),
        ],
    )
    monkeypatch.setattr(
        prompt_builder.schema_context,
        "recall_columns_for_missing",
        lambda *args, **kwargs: {},
    )
    captured: dict = {}

    def fake_schema(**kwargs):
        captured.update(kwargs)
        return "PLAN_SCHEMA"

    monkeypatch.setattr(prompt_builder.schema_context, "build_schema_text", fake_schema)
    result = prompt_builder.build_generate_messages(
        "查询欠费，包括列：用户编号、欠费金额",
        ds_id=2,
        plan_tables=["m_c_cons"],
    )
    assert result.schema_text == "PLAN_SCHEMA"
    assert "m_c_cons" in captured["table_columns"]
    assert captured["fallback_limit"] == 0
