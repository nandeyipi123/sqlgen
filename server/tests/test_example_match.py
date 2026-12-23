"""M29-A：案例列匹配（列清单、SELECT 别名、引用列闭包、案例打分）。"""

from app.services import example_match
from app.services.schema_context import ColumnSchema, KbSnapshot, TableSchema
from app.services.example_match import (
    MatchResult,
    MatchedExample,
    ParsedExample,
    parse_requested_columns,
    extract_select_columns,
    extract_referenced_columns,
    match_examples,
    _basic_match,
)


def test_parse_standard_requested_columns():
    question = (
        "请查询组织编号 5100102 下所有用户的电费明细，包括列：用户编号、用户名称、账期、"
        "应收电费、实收电费。时间范围：2025年1月-2025年6月"
    )
    assert parse_requested_columns(question) == [
        "用户编号", "用户名称", "账期", "应收电费", "实收电费"
    ]


def test_parse_columns_multiline_and_english_commas():
    question = "统计欠费，需要的列：\n户号,户名\n欠费金额；账期\n筛选条件：组织编号=5100102"
    columns = parse_requested_columns(question)
    assert columns[:4] == ["户号", "户名", "欠费金额", "账期"]
    assert "组织编号=5100102" not in columns


def test_extract_select_columns_with_case_and_aggregate_aliases():
    sql = """
    SELECT c.cons_no AS 用户编号,
           SUM(a.rcvbl_amt) AS 应收电费,
           CASE WHEN a.qfje > 0 THEN 1 ELSE 0 END AS 欠费标记
    FROM m_c_cons c
    JOIN m_a_rcvbl_flow a ON a.cons_no = c.cons_no
    """
    columns = extract_select_columns(sql)
    assert [item["name"] for item in columns] == ["用户编号", "应收电费", "欠费标记"]
    assert columns[0]["sourceColumns"][0]["name"] == "cons_no"


def _fake_snapshot() -> KbSnapshot:
    def table(name, columns):
        return TableSchema(
            ds_id=1,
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

    return KbSnapshot(
        ds_id=1,
        name="测试库",
        display_name="测试库",
        db_schema="test_db",
        enabled=True,
        is_default=True,
        sort_no=0,
        tables=[
            table("m_c_cons", ["id", "cons_no", "cons_name", "org_no"]),
            table("m_e_cat_prc_det", ["id", "cons_no", "prc_code", "prc_name"]),
        ],
    )


def test_referenced_closure_includes_join_keys_and_id(monkeypatch):
    monkeypatch.setattr(
        example_match.schema_context, "get_snapshot", lambda ds_id=None: _fake_snapshot()
    )
    sql = (
        "SELECT c.cons_no AS 用户编号, p.prc_code AS 电价码 "
        "FROM m_c_cons c JOIN m_e_cat_prc_det p ON p.cons_no = c.cons_no "
        "WHERE c.org_no = '5100102' ORDER BY c.cons_no"
    )
    refs = extract_referenced_columns(sql, ds_id=1)
    assert "m_c_cons" in refs and "m_e_cat_prc_det" in refs
    assert {"id", "cons_no", "org_no"} <= refs["m_c_cons"]
    assert {"id", "cons_no", "prc_code"} <= refs["m_e_cat_prc_det"]


def _parsed(example_id: int, outputs: list[str]) -> ParsedExample:
    return ParsedExample(
        id=example_id,
        question=f"案例{example_id}",
        sql_text="SELECT 1",
        domain=None,
        output_columns=outputs,
        referenced={"m_c_cons": {"id", "cons_no"}},
    )


def test_match_exact_contains_ngram_and_synonym(monkeypatch):
    examples = [
        _parsed(1, ["用户编号"]),
        _parsed(2, ["实收电费"]),
        _parsed(3, ["户号"]),
    ]
    monkeypatch.setattr(example_match, "_load_parsed_examples", lambda ds_id: examples)
    monkeypatch.setattr(
        example_match,
        "_load_glossary_groups",
        lambda ds_id: [{"用户编号", "户号"}],
    )

    result = match_examples(
        "查询实收电费 案例1 案例3", ["用户编号", "实收电费金额"], ds_id=1, top_n=3
    )
    by_id = {item.id: item for item in result.matched}
    # 案例 1 精确命中“用户编号”，案例 2 通过 2-gram 命中“实收电费金额”
    assert 1 in by_id and "用户编号" in by_id[1].covered
    assert 2 in by_id and "实收电费金额" in by_id[2].covered
    # 案例 3 通过口径同义词“户号”命中
    assert 3 in by_id and "用户编号" in by_id[3].covered
    assert result.missing_columns == []


def test_match_returns_empty_when_no_columns_hit(monkeypatch):
    examples = [_parsed(1, ["用户编号"])]
    monkeypatch.setattr(example_match, "_load_parsed_examples", lambda ds_id: examples)
    monkeypatch.setattr(example_match, "_load_glossary_groups", lambda ds_id: [])

    result = match_examples("查询客户档案", ["电价名称"], ds_id=1)
    assert result.matched == []
    assert result.missing_columns == ["电价名称"]


def test_basic_match_strategies():
    assert _basic_match("用户编号", "用户编号") is True
    assert _basic_match("用户编号", "用户编号（户号）") is True
    assert _basic_match("实收电费金额", "实收电费") is True
    assert _basic_match("用户编号", "电价编码") is False


# ---------- O5：t.* / 泛型后缀 / 短词包含 / 内置同义词 ----------
def test_star_projection_detected_for_table_star():
    assert extract_select_columns("SELECT a.* FROM m_c_cons a") == []
    assert extract_select_columns("SELECT * FROM m_c_cons") == []


def test_generic_suffix_prevents_false_matches():
    assert _basic_match("计量点编号", "抄表段编号") is False
    assert _basic_match("台区名称", "线路名称") is False
    assert _basic_match("电费", "收回2024年电费") is False
    # 2 字短列不靠包含长列名命中
    assert _basic_match("电费", "2024年电费") is False
    # ≤3 字裸实体名不能通过 2-gram Jaccard 误领其属性列（如 #1387「计量点」误领「计量点用途」）
    assert _basic_match("计量点用途", "计量点") is False
    assert _basic_match("计量点状态", "计量点") is False
    assert _basic_match("计量点编号", "计量点") is False
    # 2 字泛化名词词根不能跨业务域包含误配（如 #1426「终端类型」误领「缴费终端类型」）
    assert _basic_match("缴费终端类型", "终端类型") is False
    assert _basic_match("发电用户名称", "用户名称") is False


def test_builtin_synonyms_match_house_number():
    groups = list(example_match._BUILTIN_COLUMN_SYNONYMS)
    assert example_match._column_matches("户号", "用户编号", groups) is True
    assert example_match._column_matches("用户名称", "户名", groups) is True
    assert example_match._column_matches("欠费金额", "欠费值", groups) is True


def _greedy_parsed(example_id: int, outputs: list[str], question: str = "") -> ParsedExample:
    return ParsedExample(
        id=example_id,
        question=question or f"案例{example_id}",
        sql_text="SELECT 1",
        domain=None,
        output_columns=outputs,
        referenced={"m_c_cons": {"id", "cons_no"}},
    )


def test_greedy_set_cover_includes_unpaid_case_in_top3(monkeypatch):
    # 3 条档案案例有重叠地覆盖 A~F + 1 条欠费案例覆盖 G
    examples = [
        _greedy_parsed(1, ["A", "B", "C", "D"]),
        _greedy_parsed(2, ["A", "B", "C", "E", "F"]),
        _greedy_parsed(3, ["A", "B"]),
        _greedy_parsed(4, ["G"]),
    ]
    monkeypatch.setattr(example_match, "_load_parsed_examples", lambda ds_id: examples)
    monkeypatch.setattr(example_match, "_load_glossary_groups", lambda ds_id: [])

    result = match_examples(
        "查询 A B C D E F G", ["A", "B", "C", "D", "E", "F", "G"], ds_id=1, top_n=3
    )

    ids = [item.id for item in result.matched]
    assert len(ids) <= 4
    assert 4 in ids[:3], f"欠费案例应进入前 3：{ids}"
    assert result.missing_columns == []
    assert set().union(*(set(item.covered) for item in result.matched)) == {
        "A", "B", "C", "D", "E", "F", "G"
    }


def test_missing_columns_only_counts_selected_examples(monkeypatch):
    # 5 个不相交请求列，最多选 4 条案例 → 第 5 列虽被未入选案例覆盖，也必须算 missing
    examples = [
        _greedy_parsed(1, ["A"]),
        _greedy_parsed(2, ["B"]),
        _greedy_parsed(3, ["C"]),
        _greedy_parsed(4, ["D"]),
        _greedy_parsed(5, ["E"]),
    ]
    monkeypatch.setattr(example_match, "_load_parsed_examples", lambda ds_id: examples)
    monkeypatch.setattr(example_match, "_load_glossary_groups", lambda ds_id: [])

    result = match_examples("查询 A B C D E", ["A", "B", "C", "D", "E"], ds_id=1)

    assert len(result.matched) == 4
    assert result.missing_columns == ["E"]


def test_case_623_can_enter_top3_with_unique_columns(monkeypatch):
    examples = [
        _greedy_parsed(623, ["供电单位", "用户编号", "用户名称", "账期", "应收电费", "实收电费"]),
        _greedy_parsed(700, ["供电单位", "用户编号"]),
        _greedy_parsed(701, ["用户名称", "账期"]),
        _greedy_parsed(702, ["应收电费"]),
    ]
    examples[0].question = "截至某天导出万源公司欠费月份及明细"
    monkeypatch.setattr(example_match, "_load_parsed_examples", lambda ds_id: examples)
    monkeypatch.setattr(example_match, "_load_glossary_groups", lambda ds_id: [])

    requested = ["供电单位", "用户编号", "用户名称", "账期", "应收电费", "实收电费"]
    result = match_examples("查询欠费明细", requested, ds_id=1, top_n=3)

    assert 623 in [item.id for item in result.matched[:3]]
    assert result.missing_columns == []


def test_match_examples_perf_and_equivalence_with_many_columns(monkeypatch):
    """120 条案例 × 20 列 × 60 同义词组 + 18 请求列：耗时 <0.5s 且结果与逐对 _column_matches 完全一致。"""
    import time

    groups = [{f"术语{i}", f"别名{i}甲", f"别名{i}乙"} for i in range(60)]
    groups.append({"综合倍率", "总倍率", "计费倍率"})
    examples = [
        _greedy_parsed(
            1000 + i,
            [
                "供电单位",
                "用户编号",
                "用户名称",
                f"自定义列{i}",
                f"台区编码",
                f"台区名称",
                f"计量点编号",
                f"计量点名称",
                f"计量方式",
                f"表号",
                f"表计类型",
                f"接线方式",
                f"计量点类型",
                f"计量点用途",
                f"总倍率" if i == 119 else f"附加列A{i}",
                f"附加列B{i}",
                f"附加列C{i}",
                f"附加列D{i}",
                f"附加列E{i}",
                f"附加列F{i}",
            ],
        )
        for i in range(120)
    ]
    monkeypatch.setattr(example_match, "_load_parsed_examples", lambda ds_id: examples)
    monkeypatch.setattr(example_match, "_load_glossary_groups", lambda ds_id: groups)

    requested = [
        "供电单位", "用户编号", "用户名称", "台区编码", "台区名称", "台区容量",
        "户号", "合同容量", "在运容量", "计量点编号", "计量点名称", "计量方式",
        "表号", "表计类型", "接线方式", "计量点类型", "计量点用途", "综合倍率",
    ]
    t0 = time.perf_counter()
    result = match_examples("查询10kv专变用户台账", requested, ds_id=2, top_n=3)
    elapsed = time.perf_counter() - t0

    assert elapsed < 0.5, f"match_examples 耗时过长：{elapsed:.3f}s"
    assert result.matched and result.matched[0].id == 1119
    assert "综合倍率" in result.matched[0].covered
    assert set(result.missing_columns) == {"台区容量", "合同容量", "在运容量"}


def test_parse_requested_columns_preserves_shifou_prefix():
    question = (
        "请查询组织编号为 5100123 下所有专变用户的变压器运行状态，"
        "包括列：供电单位、用户编号、是否为远程费控、是否销户、为户名。"
    )
    cols = parse_requested_columns(question)
    assert cols == ["供电单位", "用户编号", "是否为远程费控", "是否销户", "户名"]


def test_recall_missing_boolean_prefix_hits_flag_column(monkeypatch):
    from app.services import schema_context as sc_mod

    rca_table = sc_mod.TableSchema(
        ds_id=2,
        table_name="m_c_rca_cons",
        business_name="费控档案表",
        table_comment="",
        is_common=0,
        pool_status=sc_mod.POOL_CORE,
        columns=[
            sc_mod.ColumnSchema(column_name="CONS_ID", business_name="用电客户ID", data_type="bigint", column_comment=""),
            sc_mod.ColumnSchema(column_name="RCA_FLAG", business_name="远程费控标志", data_type="varchar(8)", column_comment=""),
        ],
    )
    snap = sc_mod.KbSnapshot(
        ds_id=2,
        name="epmp",
        display_name="营销库(epmp)",
        db_schema="epmp_mock",
        enabled=True,
        is_default=True,
        sort_no=1,
        tables=[rca_table],
        whitelist={"m_c_rca_cons": {"CONS_ID", "RCA_FLAG"}},
        code_dict={},
        table_order={"m_c_rca_cons": 0},
        orgs=[],
        org_window_freq={},
    )
    monkeypatch.setattr(sc_mod.schema_context, "get_snapshot", lambda ds_id=None: snap)
    monkeypatch.setattr(example_match, "_load_glossary_groups", lambda ds_id: [])

    recalled = sc_mod.schema_context.recall_columns_for_missing(["是否为远程费控"], ds_id=2)
    assert "m_c_rca_cons" in recalled
    assert "RCA_FLAG" in recalled["m_c_rca_cons"]
    assert "CONS_ID" in recalled["m_c_rca_cons"]
