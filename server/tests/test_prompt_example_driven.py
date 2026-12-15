"""M29-A：prompt 案例驱动注入（命中裁剪 / 回退旧逻辑 / 开关关闭）。"""

from app.services import prompt_builder
from app.services.example_match import MatchResult, MatchedExample
from app.services.example_service import ExampleHit


def _matched() -> MatchedExample:
    return MatchedExample(
        id=7,
        question="欠费案例问题",
        sql_text="SELECT c.cons_no AS 用户编号, SUM(a.qfje) AS 欠费金额 FROM m_c_cons c JOIN m_a_rcvbl_flow a ON a.cons_no=c.cons_no",
        score=7.0,
        covered=["用户编号", "欠费金额"],
        missing=["不存在列"],
        domain="电费",
        referenced={
            "m_c_cons": {"id", "cons_no"},
            "m_a_rcvbl_flow": {"id", "cons_no", "qfje"},
        },
    )


def _patch_common(monkeypatch):
    monkeypatch.setattr(
        prompt_builder,
        "load_template",
        lambda code, ds_id=None: "SCHEMA:{schema}\nEXAMPLES:{examples}\nGLOSSARY:{glossary}\nORGS:{orgs}",
    )
    monkeypatch.setattr(
        prompt_builder,
        "build_glossary_context",
        lambda question, ds_id=None: ("", [], []),
    )
    monkeypatch.setattr(
        prompt_builder.schema_context,
        "recall_columns_for_missing",
        lambda *args, **kwargs: {},
    )
    monkeypatch.setattr(
        prompt_builder.schema_context,
        "get_whitelist",
        lambda ds_id=None: {
            "m_c_cons": {"id", "cons_no", "cons_name"},
            "m_a_rcvbl_flow": {"id", "cons_no", "qfje"},
        },
    )


def test_hit_case_uses_trimmed_schema_and_matched_examples(monkeypatch):
    _patch_common(monkeypatch)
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
            matched=[_matched()],
            missing_columns=["不存在列"],
            requested_columns=requested,
        ),
    )
    monkeypatch.setattr(prompt_builder.example_service, "search", lambda *args, **kwargs: [])
    captured: dict = {}

    def fake_schema(**kwargs):
        captured.update(kwargs)
        return "CASE_TRIMMED_SCHEMA"

    monkeypatch.setattr(prompt_builder.schema_context, "build_schema_text", fake_schema)

    result = prompt_builder.build_generate_messages("查询欠费，包括列：用户编号、欠费金额", ds_id=2)

    assert result.schema_text == "CASE_TRIMMED_SCHEMA"
    assert captured["table_columns"]["m_c_cons"] == {"id", "cons_no"}
    assert captured["table_columns"]["m_a_rcvbl_flow"] == {"id", "cons_no", "qfje"}
    assert result.requested_columns == ["用户编号", "欠费金额"]
    assert result.matched_examples == [
        {"id": 7, "score": 7.0, "covered": ["用户编号", "欠费金额"]}
    ]
    assert result.missing_columns == ["不存在列"]
    assert "欠费案例问题" in result.examples_text
    assert result.examples[0].id == 7
    assert "CASE_TRIMMED_SCHEMA" in result.messages[0]["content"]


def test_no_match_falls_back_to_old_behavior(monkeypatch):
    _patch_common(monkeypatch)
    monkeypatch.setattr(prompt_builder.settings, "example_driven_schema", True)
    monkeypatch.setattr(
        prompt_builder.example_match,
        "parse_requested_columns",
        lambda question: ["用户编号"],
    )
    monkeypatch.setattr(
        prompt_builder.example_match,
        "match_examples",
        lambda *args, **kwargs: MatchResult(matched=[], missing_columns=["用户编号"]),
    )
    old_hit = ExampleHit(
        id=99,
        question="旧范例",
        sql_text="SELECT 1",
        domain=None,
        tables=["m_c_cons"],
        score=1.0,
    )
    monkeypatch.setattr(prompt_builder.example_service, "search", lambda *args, **kwargs: [old_hit])
    captured: dict = {}

    def fake_schema(**kwargs):
        captured.update(kwargs)
        return "OLD_SCHEMA"

    monkeypatch.setattr(prompt_builder.schema_context, "build_schema_text", fake_schema)

    result = prompt_builder.build_generate_messages("查询客户档案，包括列：用户编号", ds_id=2)

    assert "table_columns" not in captured
    assert result.schema_text == "OLD_SCHEMA"
    assert "旧范例" in result.examples_text
    assert result.requested_columns == []
    assert result.examples[0].id == 99


def test_switch_off_skips_case_matching(monkeypatch):
    _patch_common(monkeypatch)
    monkeypatch.setattr(prompt_builder.settings, "example_driven_schema", False)

    def forbidden(*args, **kwargs):
        raise AssertionError("开关关闭时不应做案例匹配")

    monkeypatch.setattr(prompt_builder.example_match, "parse_requested_columns", forbidden)
    monkeypatch.setattr(prompt_builder.example_service, "search", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        prompt_builder.schema_context,
        "build_schema_text",
        lambda **kwargs: "OFF_SCHEMA",
    )

    result = prompt_builder.build_generate_messages("查询欠费，包括列：用户编号", ds_id=2)
    assert result.schema_text == "OFF_SCHEMA"
    assert result.requested_columns == []


def test_all_case_tables_outside_pool_falls_back(monkeypatch):
    _patch_common(monkeypatch)
    monkeypatch.setattr(prompt_builder.settings, "example_driven_schema", True)
    monkeypatch.setattr(
        prompt_builder.example_match,
        "parse_requested_columns",
        lambda question: ["用户编号"],
    )
    monkeypatch.setattr(
        prompt_builder.example_match,
        "match_examples",
        lambda *args, **kwargs: MatchResult(
            matched=[_matched()], missing_columns=[], requested_columns=["用户编号"]
        ),
    )
    # 案例引用的表都不在池
    monkeypatch.setattr(
        prompt_builder.schema_context, "get_whitelist", lambda ds_id=None: {}
    )
    old_hit = ExampleHit(
        id=100, question="回退范例", sql_text="SELECT 1", domain=None, tables=[], score=1.0
    )
    monkeypatch.setattr(prompt_builder.example_service, "search", lambda *args, **kwargs: [old_hit])
    captured: dict = {}

    def fake_schema(**kwargs):
        captured.update(kwargs)
        return "FALLBACK_SCHEMA"

    monkeypatch.setattr(prompt_builder.schema_context, "build_schema_text", fake_schema)

    result = prompt_builder.build_generate_messages("查询欠费，包括列：用户编号", ds_id=2)
    assert "table_columns" not in captured
    assert result.schema_text == "FALLBACK_SCHEMA"
    assert "回退范例" in result.examples_text


# ---------- O6：缺失列反查 / 口径关联表 / 兜底控制 ----------
def test_missing_column_recall_injected_and_fallback_limit(monkeypatch):
    _patch_common(monkeypatch)
    monkeypatch.setattr(prompt_builder.settings, "example_driven_schema", True)
    monkeypatch.setattr(
        prompt_builder.example_match,
        "parse_requested_columns",
        lambda question: ["用户编号", "欠费金额"],
    )
    matched = _matched()
    matched.missing = ["欠费金额"]
    monkeypatch.setattr(
        prompt_builder.example_match,
        "match_examples",
        lambda question, requested, ds_id=None: MatchResult(
            matched=[matched],
            missing_columns=["欠费金额"],
            requested_columns=requested,
        ),
    )
    monkeypatch.setattr(prompt_builder.example_service, "search", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        prompt_builder.schema_context,
        "get_whitelist",
        lambda ds_id=None: {
            "m_c_cons": {"id", "cons_no", "cons_name"},
            "m_a_rcvbl_flow": {"id", "cons_no", "qfje", "org_no"},
        },
    )
    recall_calls: list = []

    def fake_recall(missing, ds_id=None, **kwargs):
        recall_calls.append((missing, kwargs))
        return {"m_a_rcvbl_flow": {"qfje", "id", "cons_no"}}

    monkeypatch.setattr(prompt_builder.schema_context, "recall_columns_for_missing", fake_recall)
    captured: dict = {}

    def fake_schema(**kwargs):
        captured.update(kwargs)
        return "TRIMMED_WITH_RECALL"

    monkeypatch.setattr(prompt_builder.schema_context, "build_schema_text", fake_schema)

    result = prompt_builder.build_generate_messages("查询欠费，包括列：用户编号、欠费金额", ds_id=2)

    assert result.schema_text == "TRIMMED_WITH_RECALL"
    assert result.missing_columns == ["欠费金额"]
    assert captured["table_columns"]["m_a_rcvbl_flow"] >= {"qfje", "id", "cons_no"}
    assert captured["fallback_limit"] == prompt_builder.settings.example_fallback_table_limit
    assert recall_calls and "m_a_rcvbl_flow" in captured["table_columns"]


def test_no_missing_sets_fallback_limit_zero(monkeypatch):
    _patch_common(monkeypatch)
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
            matched=[_matched()], missing_columns=[], requested_columns=requested
        ),
    )
    monkeypatch.setattr(prompt_builder.example_service, "search", lambda *args, **kwargs: [])
    captured: dict = {}

    def fake_schema(**kwargs):
        captured.update(kwargs)
        return "TRIMMED_NO_FALLBACK"

    monkeypatch.setattr(prompt_builder.schema_context, "build_schema_text", fake_schema)

    result = prompt_builder.build_generate_messages("查询欠费，包括列：用户编号、欠费金额", ds_id=2)

    assert result.schema_text == "TRIMMED_NO_FALLBACK"
    assert captured["fallback_limit"] == 0
    assert result.missing_columns == []


def test_glossary_related_tables_merged_into_case_schema(monkeypatch):
    _patch_common(monkeypatch)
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
            matched=[_matched()], missing_columns=[], requested_columns=requested
        ),
    )
    monkeypatch.setattr(prompt_builder.example_service, "search", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        prompt_builder,
        "build_glossary_context",
        lambda question, ds_id=None: ("- 欠费口径", ["- 欠费口径"], ["m_a_rcvbl_flow", "not_in_pool"]),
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
        prompt_builder,
        "_key_columns_for",
        lambda table_name, ds_id: {"id", "cons_no"},
    )
    captured: dict = {}

    def fake_schema(**kwargs):
        captured.update(kwargs)
        return "TRIMMED_GLOSSARY"

    monkeypatch.setattr(prompt_builder.schema_context, "build_schema_text", fake_schema)

    result = prompt_builder.build_generate_messages(
        "查询欠费，包括列：用户编号、欠费金额；口径：欠费", ds_id=2
    )

    assert result.schema_text == "TRIMMED_GLOSSARY"
    assert "m_a_rcvbl_flow" in captured["table_columns"]
    assert {"id", "cons_no"} <= captured["table_columns"]["m_a_rcvbl_flow"]
    assert "not_in_pool" not in captured["table_columns"]
    assert captured["extra_tables"] == ["m_a_rcvbl_flow"]
    assert captured["fallback_limit"] == 0
