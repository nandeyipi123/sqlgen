"""M27：召回只允许核心池表（pool_status=1）参与。

用 monkeypatch 构造 KbSnapshot 测纯函数，不依赖真实 DB 数据。
"""

import re

from app.services.schema_context import (
    KbSnapshot,
    SchemaContext,
    TableSchema,
    ColumnSchema,
    POOL_CORE,
)


def _column(name: str, business_name: str | None = None) -> ColumnSchema:
    return ColumnSchema(
        column_name=name,
        business_name=business_name,
        data_type="varchar(32)",
        column_comment=None,
    )


def _table(
    name: str,
    *,
    pool: int,
    common: int = 0,
    business_name: str | None = None,
    columns: list[ColumnSchema] | None = None,
) -> TableSchema:
    return TableSchema(
        ds_id=1,
        table_name=name,
        business_name=business_name,
        table_comment=None,
        is_common=common,
        pool_status=pool,
        columns=columns if columns is not None else [_column("id")],
    )


def _snapshot(tables: list[TableSchema]) -> KbSnapshot:
    order = {table.table_name.lower(): index for index, table in enumerate(tables)}
    whitelist = {
        table.table_name: {column.column_name for column in table.columns}
        for table in tables
        if table.pool_status == POOL_CORE
    }
    return KbSnapshot(
        ds_id=1,
        name="测试库",
        display_name="测试库",
        db_schema="test_db",
        enabled=True,
        is_default=True,
        sort_no=0,
        tables=tables,
        whitelist=whitelist,
        table_order=order,
    )


def _context(tables: list[TableSchema]) -> SchemaContext:
    context = SchemaContext()
    context._snapshots = {1: _snapshot(tables)}  # noqa: SLF001 - 测试直接注入快照
    context._default_ds_id = 1  # noqa: SLF001
    context._loaded = True  # noqa: SLF001
    return context


def test_pool_outside_table_never_recalled_even_if_common_and_matching():
    outside = _table(
        "m_outside_arc",
        pool=0,
        common=1,
        business_name="欠费清单",
        columns=[_column("qfje", "欠费金额")],
    )
    pool_table = _table("m_pool", pool=1, business_name="客户档案")
    context = _context([outside, pool_table])

    recalled = context.recall_tables("查询欠费清单和欠费金额", top_n=8, ds_id=1)

    assert "m_outside_arc" not in recalled
    assert "m_pool" in recalled


def test_pool_tables_common_wins_on_tie():
    common = _table("m_pool_common", pool=1, common=1, business_name="客户档案")
    normal = _table("m_pool_normal", pool=1, common=0, business_name="客户档案")
    context = _context([normal, common])

    recalled = context.recall_tables("查客户", top_n=1, ds_id=1)
    assert recalled == ["m_pool_common"]

    recalled_all = context.recall_tables("查客户", top_n=8, ds_id=1)
    assert recalled_all[0] == "m_pool_common"


def test_top_n_larger_than_pool_count_returns_available():
    tables = [
        _table("m_pool_1", pool=1),
        _table("m_pool_2", pool=1),
        _table("m_pool_3", pool=1),
    ] + [_table(f"m_out_{index}", pool=0) for index in range(10)]
    context = _context(tables)

    recalled = context.recall_tables("随便问一个没有命中词的问题", top_n=8, ds_id=1)

    assert len(recalled) == 3
    assert set(recalled) == {"m_pool_1", "m_pool_2", "m_pool_3"}


def test_build_schema_text_only_injects_pool_tables():
    # 超过 40 张核心表才触发召回；构造 41 张池内 + 42 张池外
    pool_tables = [
        _table(f"m_pool_{index}", pool=1, business_name="欠费清单" if index == 0 else f"池内表{index}")
        for index in range(41)
    ]
    outside_tables = [
        _table(
            f"m_out_{index}",
            pool=0,
            business_name="欠费清单",
            columns=[_column("qfje", "欠费金额")],
        )
        for index in range(42)
    ]
    snap = _snapshot(pool_tables + outside_tables)
    context = SchemaContext()
    context._snapshots = {1: snap}  # noqa: SLF001
    context._default_ds_id = 1  # noqa: SLF001
    context._loaded = True  # noqa: SLF001

    text = context.build_schema_text(question="查询欠费清单和欠费金额", ds_id=1)

    injected = re.findall(r"^### (\S+)", text, flags=re.MULTILINE)
    assert injected, "应至少注入一张表"
    pool_names = {table.table_name for table in pool_tables}
    assert set(injected) <= pool_names, f"注入了池外表：{set(injected) - pool_names}"
    assert all(not name.startswith("m_out_") for name in injected)
