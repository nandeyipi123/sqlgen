"""M29-A：schema 按案例引用列裁剪（build_schema_text table_columns）。"""

import re

from app.services import schema_context as schema_context_module
from app.services.schema_context import (
    ColumnSchema,
    KbSnapshot,
    SchemaContext,
    TableSchema,
)
from app.services.text_utils import estimate_tokens


def _column(name: str, business_name: str | None = None) -> ColumnSchema:
    return ColumnSchema(
        column_name=name,
        business_name=business_name or name,
        data_type="varchar(32)",
        column_comment=None,
    )


def _table(name: str, columns: list[str], pool: int = 1, common: int = 0) -> TableSchema:
    return TableSchema(
        ds_id=1,
        table_name=name,
        business_name=name,
        table_comment=None,
        is_common=common,
        pool_status=pool,
        columns=[_column(column) for column in columns],
    )


def _context(tables: list[TableSchema]) -> SchemaContext:
    snapshot = KbSnapshot(
        ds_id=1,
        name="测试库",
        display_name="测试库",
        db_schema="test_db",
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
    context._snapshots = {1: snapshot}  # noqa: SLF001 - 测试直接注入快照
    context._default_ds_id = 1  # noqa: SLF001
    context._loaded = True  # noqa: SLF001
    return context


def test_trimmed_table_only_renders_specified_columns():
    context = _context(
        [
            _table("m_c_cons", ["id", "cons_no", "cons_name", "org_no"]),
            _table("m_a_rcvbl_flow", ["id", "cons_no", "rcvbl_amt"]),
        ]
    )
    text = context.build_schema_text(
        ds_id=1,
        table_columns={
            "m_c_cons": {"id", "cons_no"},
        },
    )
    assert "### m_c_cons" in text
    assert "| cons_no |" in text and "| id |" in text
    assert "| cons_name |" not in text and "| org_no |" not in text
    # 未指定表仍完整渲染（这里会作为兜底表）
    assert "### m_a_rcvbl_flow" in text
    assert "| rcvbl_amt |" in text


def test_join_key_stays_in_trimmed_columns():
    context = _context(
        [
            _table("m_c_cons", ["id", "cons_no", "cons_name"]),
            _table("m_e_cat_prc_det", ["id", "cons_no", "prc_code"]),
        ]
    )
    text = context.build_schema_text(
        ds_id=1,
        table_columns={
            "m_c_cons": {"id", "cons_no", "cons_name"},
            "m_e_cat_prc_det": {"id", "cons_no", "prc_code"},
        },
    )
    for table_name in ("m_c_cons", "m_e_cat_prc_det"):
        section = text.split(f"### {table_name}", 1)[1]
        assert "| cons_no |" in section
        assert "| id |" in section


def test_forced_tables_survive_small_budget(monkeypatch):
    monkeypatch.setattr(schema_context_module, "schema_token_budget", lambda count: 40)
    context = _context(
        [
            _table("m_case_table", ["id", "cons_no", "cons_name"]),
            _table("m_fallback_table", ["id", "fallback_col"]),
        ]
    )
    text = context.build_schema_text(
        ds_id=1,
        table_columns={"m_case_table": {"id", "cons_no"}},
    )
    assert "### m_case_table" in text
    assert "### m_fallback_table" not in text, "预算超限应先丢兜底表"
    # 强制表本身超出小预算也照常保留
    assert "| cons_no |" in text


def test_without_table_columns_keeps_old_behavior():
    context = _context([_table("m_c_cons", ["id", "cons_no", "cons_name"])])
    text = context.build_schema_text(ds_id=1)
    assert "### m_c_cons" in text
    assert "| cons_name |" in text


# ---------- O1：超大枚举按需裁剪 ----------
def _enum_col(
    name: str,
    pairs,
    *,
    code_type: str | None = "statusCode",
    value_source: str = "CODE_DICT",
) -> ColumnSchema:
    return ColumnSchema(
        column_name=name,
        business_name=name,
        data_type="varchar(32)",
        column_comment=None,
        code_type=code_type,
        value_source=value_source,
        pairs=[(str(v), str(l)) for v, l in pairs],
    )


def _enum_table(name: str, columns: list[ColumnSchema]) -> TableSchema:
    return TableSchema(
        ds_id=1,
        table_name=name,
        business_name=name,
        table_comment=None,
        is_common=0,
        pool_status=1,
        columns=columns,
    )


def test_small_enum_still_full_and_enum_cache_works():
    small = [("01", "正常"), ("02", "暂停")]
    table = _enum_table(
        "m_t",
        [
            _enum_col("khzt", small),
            _enum_col("khzt2", small),
        ],
    )
    context = _context([table])
    text = context.build_schema_text(ds_id=1)
    lines = [line for line in text.splitlines() if "khzt" in line or "khzt2" in line]
    assert "枚举：01=正常, 02=暂停" in lines[0]
    assert "枚举同上（同 m_t.khzt）" in lines[1]


def test_large_enum_no_hit_folds_and_row_is_short():
    pairs = [(str(i), f"类别{i}") for i in range(1, 714)]
    table = _enum_table("m_t", [_enum_col("trade_code", pairs, code_type="tradeCode")])
    context = _context([table])
    text = context.build_schema_text(ds_id=1, question="查询欠费清单")
    row = next(line for line in text.splitlines() if line.startswith("| trade_code |"))
    assert "代码表 m_p_code(code_type='tradeCode', 共713项)" in row
    assert "类别1" not in row
    assert len(row) < 200, f"trade_code 行仍过长：{len(row)}"
    # 裁剪不影响其它字段（这里没有其它字段），并且未命中时的说明可读
    assert "展示中文请 JOIN m_p_code" in row


def test_large_enum_with_hit_expands_partial():
    pairs = [("100", "大工业用电"), ("301", "农业排灌")] + [
        (str(i), f"类别{i}") for i in range(1, 30)
    ]
    table = _enum_table("m_t", [_enum_col("trade_code", pairs, code_type="tradeCode")])
    context = _context([table])
    text = context.build_schema_text(ds_id=1, question="查询大工业用电客户")
    row = next(line for line in text.splitlines() if line.startswith("| trade_code |"))
    assert "部分命中枚举：" in row
    assert "100=大工业用电" in row
    assert "完整代码见 m_p_code(code_type='tradeCode', 共31项)" in row


def test_large_enum_hits_capped_at_15():
    pairs = [(str(i), f"电费项目{i}") for i in range(1, 31)]
    table = _enum_table("m_t", [_enum_col("fee_code", pairs, code_type="feeCode")])
    context = _context([table])
    text = context.build_schema_text(ds_id=1, question="查询电费项目")
    row = next(line for line in text.splitlines() if line.startswith("| fee_code |"))
    assert "部分命中枚举：" in row
    assert "电费项目15" in row
    assert "电费项目16" not in row
    assert "共30项" in row


def test_elec_type_code_hits_and_major_codes():
    pairs = [("100", "大工业用电"), ("301", "农业排灌")] + [
        (str(i), f"类别{i}") for i in range(1, 45)
    ]
    table = _enum_table(
        "m_t",
        [_enum_col("elec_type_code", pairs, code_type="elecTypeCode")],
    )
    context = _context([table])
    hit_text = context.build_schema_text(ds_id=1, question="查询大工业用电")
    hit_row = next(
        line for line in hit_text.splitlines() if line.startswith("| elec_type_code |")
    )
    assert "100=大工业用电" in hit_row
    assert "m_p_code(code_type='elecTypeCode'" in hit_row

    no_hit_text = context.build_schema_text(ds_id=1, question="查询客户档案")
    no_hit_row = next(
        line for line in no_hit_text.splitlines() if line.startswith("| elec_type_code |")
    )
    assert "大类码枚举：" in no_hit_row
    assert "100=大工业用电" in no_hit_row
    assert "m_p_code" in no_hit_row


def test_large_column_enum_keeps_first_15():
    pairs = [(str(i), f"类别{i}") for i in range(1, 26)]
    table = _enum_table(
        "m_t",
        [_enum_col("sampled", pairs, code_type=None, value_source="COLUMN_ENUM")],
    )
    context = _context([table])
    text = context.build_schema_text(ds_id=1, question="查询类别16")
    row = next(line for line in text.splitlines() if line.startswith("| sampled |"))
    assert "枚举：" in row and "共25项" in row
    assert "类别15" in row and "类别16" not in row


# ---------- O4：基础字典表常驻注入 ----------
def _o4_context() -> SchemaContext:
    fillers = [
        _table(f"t_filler_{i}", ["id", "v"], pool=1, common=1)
        for i in range(41)
    ]

    def short_table(name: str, column_names: list[str], extra: str) -> TableSchema:
        columns = [
            ColumnSchema(
                column_name=column,
                business_name=column,
                data_type="int",
                column_comment=None,
            )
            for column in column_names
        ] + [
            ColumnSchema(
                column_name=extra,
                business_name=extra,
                data_type="int",
                column_comment=None,
            )
        ]
        return TableSchema(
            ds_id=1,
            table_name=name,
            business_name=name,
            table_comment=None,
            is_common=0,
            pool_status=1,
            columns=columns,
        )

    org_columns = [
        "id", "name", "code", "short_name", "pid", "level", "id_path", "name_path", "type"
    ]
    code_columns = ["code_type", "value", "name", "p_code"]
    cons_columns = [
        "id", "cons_no", "cons_name", "cust_id", "org_no", "mr_sect_no",
        "status_code", "elec_type_code", "volt_code", "cons_sort_code",
        "ctl_mode", "elec_addr", "contract_cap", "run_cap", "build_date",
    ]
    return _context(
        fillers
        + [
            short_table("ac_org", org_columns, "extra_org"),
            short_table("m_p_code", code_columns, "extra_code"),
            short_table("m_c_cons", cons_columns, "extra_cons"),
        ]
    )


def _section(text: str, table_name: str) -> str:
    for block in re.split(r"(?=^### )", text, flags=re.MULTILINE):
        if block.startswith(f"### {table_name}"):
            return block
    return ""


def test_pinned_dict_tables_injected_and_trimmed():
    context = _o4_context()
    text = context.build_schema_text(ds_id=1, question="查询天气")
    assert "### ac_org" in text and "### m_p_code" in text
    org = _section(text, "ac_org")
    code = _section(text, "m_p_code")
    assert "| name |" in org and "| extra_org |" not in org
    assert "| code_type |" in code and "| extra_code |" not in code
    assert "| p_code |" in code and "| p_value |" not in code
    # 常见业务词不出现时，不强行带 m_c_cons（由 41 张 filler 占满召回）
    assert "### m_c_cons" not in text
    # 两张常驻表合计 < 250 tokens
    assert estimate_tokens(org) + estimate_tokens(code) < 250


def test_pinned_cons_triggered_by_keywords_and_trimmed():
    context = _o4_context()
    for question in ("查询电费", "用户欠费清单", "客户档案"):
        text = context.build_schema_text(ds_id=1, question=question)
        section = _section(text, "m_c_cons")
        assert section, f"问题 {question} 应触发 m_c_cons 常驻"
        assert "| cons_no |" in section
        assert "| extra_cons |" not in section
    # 没有业务关键词、且召回没选中时不应带 m_c_cons
    not_triggered = context.build_schema_text(ds_id=1, question="查询天气")
    assert "### m_c_cons" not in not_triggered


def test_pinned_tables_not_forced_when_table_names_explicit():
    context = _o4_context()
    text = context.build_schema_text(
        ds_id=1, table_names=["m_c_cons"], question="查询电费"
    )
    assert "### m_c_cons" in text
    assert "### ac_org" not in text and "### m_p_code" not in text
    # 显式指定时 m_c_cons 按原逻辑整表渲染（不被常驻核心列裁剪）
    assert "| extra_cons |" in _section(text, "m_c_cons")


def test_ds1_without_pinned_tables_unchanged():
    context = _context([_table("c_khxx", ["id", "khbh", "khmc"])])
    text = context.build_schema_text(ds_id=1, question="查询客户档案")
    assert "### c_khxx" in text
    assert "### ac_org" not in text and "### m_p_code" not in text and "### m_c_cons" not in text


def test_pinned_table_union_with_case_columns():
    context = _o4_context()
    text = context.build_schema_text(
        ds_id=1,
        table_columns={"ac_org": {"extra_org"}},
        question="查询电费",
    )
    section = _section(text, "ac_org")
    assert "| extra_org |" in section  # 案例字段不丢
    assert "| name |" in section and "| level |" in section  # 常驻列并集


# ---------- O6：兜底控制 / 缺失列反查 ----------
def test_fallback_limit_zero_drops_all_fallback_tables():
    context = _context(
        [
            _table("m_case_table", ["id", "cons_no"]),
            _table("m_other_table", ["id", "other_col"]),
        ]
    )
    text = context.build_schema_text(
        ds_id=1,
        table_columns={"m_case_table": {"id", "cons_no"}},
        fallback_limit=0,
    )
    assert "### m_case_table" in text
    assert "### m_other_table" not in text


def test_fallback_limit_and_extra_tables_priority():
    context = _context(
        [
            _table("m_case_table", ["id", "cons_no"]),
            _table("m_e1", ["id"]),
            _table("m_e2", ["id"]),
            _table("m_e3", ["id"]),
            _table("m_e4", ["id"]),
        ]
    )
    text = context.build_schema_text(
        ds_id=1,
        table_columns={"m_case_table": {"id", "cons_no"}},
        fallback_limit=2,
        extra_tables=["m_e2"],
    )
    headings = re.findall(r"^### (\S+)", text, flags=re.MULTILINE)
    assert headings[0] == "m_case_table"
    assert "m_e2" in headings
    assert len(headings) == 3, f"兜底应最多 2 张：{headings}"
    assert "m_e4" not in headings and "m_e3" not in headings


def _col(name: str, business_name: str) -> ColumnSchema:
    return ColumnSchema(
        column_name=name,
        business_name=business_name,
        data_type="varchar(32)",
        column_comment=None,
    )


def test_recall_columns_for_missing_scoring_and_keys(monkeypatch):
    from app.services import example_match

    monkeypatch.setattr(example_match, "_load_glossary_groups", lambda ds_id: [])

    table_a = TableSchema(
        ds_id=1,
        table_name="m_a",
        business_name="应收表",
        table_comment=None,
        is_common=0,
        pool_status=1,
        columns=[
            _col("id", "ID"),
            _col("cons_no", "用户编号"),
            _col("org_no", "单位编码"),
            _col("qfje", "欠费金额"),
            _col("cons_name", "用户名称"),
            _col("mp_no", "计量点编号"),
        ],
    )
    table_b = TableSchema(
        ds_id=1,
        table_name="m_b",
        business_name="抄表表",
        table_comment=None,
        is_common=0,
        pool_status=1,
        columns=[
            _col("id", "ID"),
            _col("cons_no", "用户编号"),
            _col("x", "抄表段编号"),
            _col("fee", "实收电费"),
        ],
    )
    context = _context([table_a, table_b])

    result = context.recall_columns_for_missing(
        ["欠费金额", "户名", "计量点编号", "实收电费金额"],
        ds_id=1,
        table_columns={"m_a": {"id"}},
        glossary_tables=[],
    )

    assert "m_a" in result
    assert {"qfje", "cons_name", "id", "cons_no", "org_no"} <= result["m_a"]
    # 户名/用户名称通过内置同义词组命中 m_a.cons_name
    assert "cons_name" in result["m_a"]
    # 抄表段编号 ≠ 计量点编号，不得进入结果
    if "m_b" in result:
        assert "x" not in result["m_b"]
    # 实收电费金额 包含 实收电费 → +4 命中 m_b.fee，并补键
    assert "m_b" in result and "fee" in result["m_b"]
    assert {"id", "cons_no"} <= result["m_b"]

