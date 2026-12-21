"""提示词组装测试：占位符替换、口径/范例注入、历史、token 截断。"""

from app.services import prompt_builder


def test_generate_placeholders_are_replaced(knowledge_ready):
    build = prompt_builder.build_generate_messages("上个月城东供电所的欠费客户清单")
    system_content = build.messages[0]["content"]

    assert "## 数据库" in system_content
    assert "json" in system_content
    # 占位符必须全部替换掉
    for placeholder in ("{schema}", "{glossary}", "{examples}"):
        assert placeholder not in system_content
    # 最后一条消息是用户问题
    assert build.messages[-1] == {"role": "user", "content": "上个月城东供电所的欠费客户清单"}
    assert build.token_estimate > 0
    assert build.token_estimate < prompt_builder.MAX_PROMPT_TOKENS


def test_glossary_hit_by_term(knowledge_ready):
    build = prompt_builder.build_generate_messages("上个月城东供电所的欠费客户清单")
    assert "欠费" in build.glossary_text
    assert "qfje" in build.glossary_text


def test_glossary_miss_when_no_terms(knowledge_ready):
    build = prompt_builder.build_generate_messages("今天天气怎么样")
    assert build.glossary_text == prompt_builder._EMPTY_GLOSSARY


def test_examples_are_injected(knowledge_ready):
    build = prompt_builder.build_generate_messages("上个月城东供电所的欠费客户清单")
    assert 0 < len(build.examples) <= prompt_builder.example_service.TOP_N
    assert "【范例 1】" in build.examples_text
    assert build.examples[0].score >= prompt_builder.example_service.MIN_SCORE


def test_history_rounds_are_included(knowledge_ready):
    history = [
        {"question": "问题一", "sql": "SELECT 1 FROM c_khxx"},
        {"question": "问题二", "sql": "SELECT 2 FROM c_khxx"},
        {"question": "旧问题（应被丢弃）", "sql": "SELECT 3 FROM c_khxx"},
    ]
    build = prompt_builder.build_generate_messages("上个月城东供电所的欠费客户清单", history=history)

    # 只带最近 2 轮：system + 2*(user+assistant) + 当前 user = 6 条
    assert len(build.messages) == 6
    contents = " ".join(message["content"] for message in build.messages)
    assert "问题一" not in contents
    assert "问题二" in contents


def test_prompt_is_trimmed_when_over_budget(knowledge_ready, monkeypatch):
    """把预算改小，验证"历史 → 范例 → schema"的裁剪顺序。"""
    monkeypatch.setattr(prompt_builder, "MAX_PROMPT_TOKENS", 300)
    history = [
        {"question": "很长的问题" * 20, "sql": "SELECT khbh FROM c_khxx"},
        {"question": "另一个很长的问题" * 20, "sql": "SELECT khmc FROM c_khxx"},
    ]
    build = prompt_builder.build_generate_messages("上个月城东供电所的欠费客户清单", history=history)

    assert build.trimmed, "超预算时必须发生裁剪"
    assert "history" in build.trimmed
    # 裁剪后要回到预算附近（允许当前问题本身的一点余量）
    assert build.token_estimate <= 340


def test_repair_prompt_placeholders():
    messages = prompt_builder.build_repair_messages(
        question="上个月城东供电所的欠费客户清单",
        last_sql="SELECT a.dfje FROM c_ysdf a",
        error="字段 c_ysdf.dfje 不存在",
        relevant_schema="### c_ysdf\n| ym | 账期 | varchar(6) |",
    )
    assert len(messages) == 2
    system_content = messages[0]["content"]
    assert "上个月城东供电所的欠费客户清单" in system_content
    assert "SELECT a.dfje FROM c_ysdf a" in system_content
    assert "字段 c_ysdf.dfje 不存在" in system_content
    assert "### c_ysdf" in system_content
    assert "json" in system_content
    for placeholder in ("{question}", "{lastSql}", "{error}", "{relevantSchema}"):
        assert placeholder not in system_content


# ---------- O8：库级模板回退 ----------
class _FakeResult:
    def __init__(self, row):
        self._row = row

    def first(self):
        return self._row


class _FakeSession:
    def __init__(self, rows):
        self._rows = list(rows)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def scalars(self, statement):
        return _FakeResult(self._rows.pop(0) if self._rows else None)


class _Row:
    def __init__(self, content):
        self.content = content


def test_load_template_prefers_ds_template(monkeypatch):
    monkeypatch.setattr(
        prompt_builder, "PlatformSession", lambda: _FakeSession([_Row("EPMP_DS_TEMPLATE")])
    )
    assert prompt_builder.load_template("GENERATE", ds_id=2) == "EPMP_DS_TEMPLATE"


def test_load_template_falls_back_to_global(monkeypatch):
    monkeypatch.setattr(
        prompt_builder,
        "PlatformSession",
        lambda: _FakeSession([None, _Row("GLOBAL_TEMPLATE")]),
    )
    assert prompt_builder.load_template("GENERATE", ds_id=2) == "GLOBAL_TEMPLATE"
    # ds_id 为空时直接查全局（只查一次）
    monkeypatch.setattr(
        prompt_builder,
        "PlatformSession",
        lambda: _FakeSession([_Row("GLOBAL_ONLY")]),
    )
    assert prompt_builder.load_template("GENERATE") == "GLOBAL_ONLY"


def test_build_generate_messages_passes_ds_id_to_template(monkeypatch):
    captured: list = []

    def fake_template(code, ds_id=None):
        captured.append((code, ds_id))
        return "SCHEMA:{schema}\nEXAMPLES:{examples}\nGLOSSARY:{glossary}\nORGS:{orgs}"

    monkeypatch.setattr(prompt_builder, "load_template", fake_template)
    monkeypatch.setattr(
        prompt_builder.schema_context, "build_schema_text", lambda **kwargs: "S"
    )
    monkeypatch.setattr(
        prompt_builder, "build_glossary_context", lambda question, ds_id=None: ("", [], [])
    )
    monkeypatch.setattr(prompt_builder.example_match, "parse_requested_columns", lambda q: [])
    monkeypatch.setattr(prompt_builder.example_service, "search", lambda *a, **k: [])

    prompt_builder.build_generate_messages("查询客户", ds_id=2)
    prompt_builder.build_generate_messages("查询客户", ds_id=1)

    assert captured == [("GENERATE", 2), ("GENERATE", 1)]


def test_repair_messages_with_glossary_and_example_hint(monkeypatch):
    monkeypatch.setattr(
        prompt_builder,
        "load_template",
        lambda code, ds_id=None: (
            "Q:{question}\nSQL:{lastSql}\nERR:{error}\nSCHEMA:{relevantSchema}"
        ),
    )
    messages = prompt_builder.build_repair_messages(
        question="问题",
        last_sql="SELECT 1",
        error="Unknown column 'x'",
        relevant_schema="### t\n| id | ID | int |",
        ds_id=2,
        glossary_text="- 欠费口径",
        example_hint="问题：示例\nSQL：SELECT 1",
    )
    content = messages[0]["content"]
    assert "## 业务口径" in content and "- 欠费口径" in content
    assert "## 参考范例" in content and "示例" in content
    # 如果模板带新占位符，则使用占位符而不是重复追加
    monkeypatch.setattr(
        prompt_builder,
        "load_template",
        lambda code, ds_id=None: "SCHEMA:{relevantSchema}\nG:{glossary}\nE:{exampleHint}",
    )
    messages2 = prompt_builder.build_repair_messages(
        question="问题",
        last_sql="SELECT 1",
        error="e",
        relevant_schema="S",
        ds_id=2,
        glossary_text="口径",
        example_hint="范例",
    )
    assert messages2[0]["content"].count("口径") == 1
    assert "## 业务口径" not in messages2[0]["content"]
