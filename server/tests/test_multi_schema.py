"""多 Schema 支持（Option A：单数据源含多业务 Schema）全面单元测试（无外部 DB 依赖）。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.api import kb as kb_api
from app.models import ColumnDict, Datasource, SqlExample, TableDict
from app.services import (
    dict_service,
    example_admin,
    example_match,
    example_service,
    exec_verifier,
    join_graph,
    sql_guard,
)
from app.services.schema_context import (
    ColumnSchema,
    KbSnapshot,
    SchemaContext,
    TableSchema,
)
from app.services.schema_utils import (
    bare_table_name,
    is_multi_schema,
    parse_required_filter_cols,
    resolve_table_name,
    split_table_name,
)
from app.tools import apply_epmp_prompts

PROJECT_ROOT = Path(__file__).resolve().parents[2]


# ---------- Fixtures / Builders ----------
def _col(name: str, biz: str | None = None) -> ColumnSchema:
    return ColumnSchema(
        column_name=name,
        business_name=biz or name,
        data_type="varchar(64)",
        column_comment=None,
    )


def _tbl(
    name: str,
    columns: list[str | tuple[str, str]],
    *,
    schema_name: str = "",
    biz: str | None = None,
    pool: int = 1,
    common: int = 0,
    required_filter_cols: list[str] | None = None,
) -> TableSchema:
    if not schema_name and "." in name:
        schema_name = split_table_name(name)[0]
    col_objs = [
        _col(c[0], c[1]) if isinstance(c, tuple) else _col(c)
        for c in columns
    ]
    return TableSchema(
        ds_id=2,
        table_name=name,
        business_name=biz or name,
        table_comment=None,
        is_common=common,
        pool_status=pool,
        columns=col_objs,
        schema_name=schema_name,
        required_filter_cols=list(required_filter_cols or []),
    )


def _multi_schema_snapshot() -> KbSnapshot:
    tables = [
        _tbl(
            "wj_pro_epmp.m_c_cons",
            [
                ("id", "主键"),
                ("cons_no", "用户编号"),
                ("cons_name", "用户名称"),
                ("org_no", "组织编号"),
                ("elec_type_code", "用电类别"),
            ],
            biz="客户档案",
            common=1,
        ),
        _tbl(
            "wj_pro_epmp.ac_org",
            ["id", "name", "code", "short_name", "pid", "level", "id_path", "name_path", "type"],
            biz="营销组织机构",
        ),
        _tbl(
            "wj_pro_epmp.m_p_code",
            ["code_type", "value", "name", "p_code"],
            biz="代码字典表",
        ),
        _tbl(
            "wj_pro_ntwx.ac_org",
            ["id", "name", "ntwx_code"],
            biz="农网组织机构",
        ),
        _tbl(
            "wj_pro_hbase.collection_load_curve_96_wide_spark",
            [
                ("id", "主键"),
                ("cons_no", "用户编号"),
                ("data_date", "数据日期"),
                ("data_month", "数据月份"),
                ("p_max", "最大负荷"),
            ],
            biz="96点负荷曲线",
            required_filter_cols=["data_date", "data_month"],
        ),
    ]
    return KbSnapshot(
        ds_id=2,
        name="epmp_multi",
        display_name="电力营销多库",
        db_schema="wj_pro_epmp",
        enabled=True,
        is_default=True,
        sort_no=0,
        tables=tables,
        whitelist={
            t.table_name: {c.column_name for c in t.columns}
            for t in tables
            if t.pool_status == 1
        },
        table_order={t.table_name.lower(): idx for idx, t in enumerate(tables)},
    )


def _ctx_from_snapshot(snapshot: KbSnapshot) -> SchemaContext:
    ctx = SchemaContext()
    ctx._snapshots = {snapshot.ds_id: snapshot}  # noqa: SLF001
    ctx._default_ds_id = snapshot.ds_id  # noqa: SLF001
    ctx._loaded = True  # noqa: SLF001
    return ctx


# ===========================================================================
# 1. schema_utils
# ===========================================================================
def test_schema_utils_split_bare_and_multi():
    assert split_table_name("wj_pro_epmp.m_c_cons") == ("wj_pro_epmp", "m_c_cons")
    assert split_table_name("`wj_pro_epmp`.`m_c_cons`") == ("wj_pro_epmp", "m_c_cons")
    assert split_table_name("m_c_cons", "wj_pro_epmp") == ("wj_pro_epmp", "m_c_cons")
    assert split_table_name("m_c_cons") == ("", "m_c_cons")
    assert bare_table_name("wj_pro_hbase.collection_load_curve_96_wide_spark") == (
        "collection_load_curve_96_wide_spark"
    )
    assert bare_table_name("m_c_cons") == "m_c_cons"
    assert is_multi_schema(["wj_pro_epmp.m_c_cons", "wj_pro_ntwx.ac_org"]) is True
    assert is_multi_schema(["m_c_cons", "ac_org"]) is False
    assert parse_required_filter_cols("data_date, data_month，data_date") == [
        "data_date",
        "data_month",
    ]


def test_schema_utils_resolve_table_name_disambiguates():
    known = {
        "wj_pro_epmp.ac_org": "wj_pro_epmp.ac_org",
        "wj_pro_ntwx.ac_org": "wj_pro_ntwx.ac_org",
        "wj_pro_epmp.m_c_cons": "wj_pro_epmp.m_c_cons",
        "wj_pro_hbase.collection_load_curve_96_wide_spark": (
            "wj_pro_hbase.collection_load_curve_96_wide_spark"
        ),
    }
    # 显式 schema.table 直接命中，绝不串库
    assert resolve_table_name("wj_pro_ntwx.ac_org", known, "wj_pro_epmp") == "wj_pro_ntwx.ac_org"
    # 裸名优先走 default_schema
    assert resolve_table_name("ac_org", known, "wj_pro_epmp") == "wj_pro_epmp.ac_org"
    # 无 default_schema 且重名歧义 -> None
    assert resolve_table_name("ac_org", known, "") is None
    # 非默认库但裸名唯一 -> 精确命中
    assert resolve_table_name(
        "collection_load_curve_96_wide_spark", known, "wj_pro_epmp"
    ) == "wj_pro_hbase.collection_load_curve_96_wide_spark"
    # 单 Schema 向后兼容
    single = {"m_c_cons": "m_c_cons", "ac_org": "ac_org"}
    assert resolve_table_name("m_c_cons", single, "epmp_mock") == "m_c_cons"


# ===========================================================================
# 2. schema_context
# ===========================================================================
def test_schema_context_pins_only_default_schema_and_renders_required_filters():
    snap = _multi_schema_snapshot()
    assert snap.default_schema == "wj_pro_epmp"
    assert snap.is_multi_schema is True

    ctx = _ctx_from_snapshot(snap)
    pinned = ctx._pinned_columns_for(snap, "查询用户欠费", None)  # noqa: SLF001
    assert "wj_pro_epmp.ac_org" in pinned
    assert "wj_pro_epmp.m_p_code" in pinned
    assert "wj_pro_epmp.m_c_cons" in pinned
    # 同名异库 wj_pro_ntwx.ac_org 绝不能被常驻注入
    assert "wj_pro_ntwx.ac_org" not in pinned

    # 渲染表头：大表必须附带 [大表必填过滤字段: data_date/data_month]
    text = ctx.build_schema_text(
        ds_id=2,
        question="查询用户最大负荷",
        table_columns={
            "m_c_cons": {"id", "cons_no", "cons_name"},  # 兼容裸表名
            "wj_pro_hbase.collection_load_curve_96_wide_spark": {"cons_no", "data_date", "p_max"},
        },
        fallback_limit=0,
        extra_tables=["wj_pro_ntwx.ac_org"],
    )
    assert "### wj_pro_epmp.m_c_cons —— 客户档案" in text
    assert (
        "### wj_pro_hbase.collection_load_curve_96_wide_spark —— 96点负荷曲线 "
        "[大表必填过滤字段: data_date/data_month]"
    ) in text
    assert "### wj_pro_epmp.ac_org" in text
    # 普通表不带大表标注
    assert "客户档案 [大表必填过滤字段" not in text


def test_schema_context_recall_columns_for_missing_accepts_bare_and_qualified(monkeypatch):
    snap = _multi_schema_snapshot()
    ctx = _ctx_from_snapshot(snap)
    monkeypatch.setattr(example_match, "_load_glossary_groups", lambda ds_id: [])
    recalled = ctx.recall_columns_for_missing(
        ["最大负荷"],
        ds_id=2,
        table_columns={"m_c_cons": {"cons_no"}},
        glossary_tables=["wj_pro_hbase.collection_load_curve_96_wide_spark"],
    )
    assert "wj_pro_hbase.collection_load_curve_96_wide_spark" in recalled
    assert "p_max" in recalled["wj_pro_hbase.collection_load_curve_96_wide_spark"]


# ===========================================================================
# 3. sql_guard
# ===========================================================================
def test_sql_guard_multi_schema_qualified_pass_and_missing_prefix_error(monkeypatch):
    snap = _multi_schema_snapshot()
    monkeypatch.setattr(sql_guard.schema_context, "get_snapshot", lambda ds_id=None: snap)

    # 合法全限定 SQL 通过
    ok_sql = (
        "SELECT c.cons_no, o.name "
        "FROM wj_pro_epmp.m_c_cons c "
        "JOIN wj_pro_epmp.ac_org o ON c.org_no = o.id"
    )
    res_ok = sql_guard.check(ok_sql, whitelist=snap.whitelist, ds_id=2)
    assert res_ok.ok is True, res_ok.errors
    assert res_ok.tables == ["wj_pro_epmp.m_c_cons", "wj_pro_epmp.ac_org"]

    # 缺少库名前缀（可解析）-> 明确提示写成 wj_pro_epmp.m_c_cons
    bare_sql = "SELECT cons_no FROM m_c_cons"
    res_bare = sql_guard.check(bare_sql, whitelist=snap.whitelist, ds_id=2)
    assert res_bare.ok is False
    assert any("表 m_c_cons 缺少库名前缀，请写成 wj_pro_epmp.m_c_cons" in e for e in res_bare.errors)

    # 缺少库名前缀且不在知识库 -> 不在当前知识库允许范围内
    ghost_sql = "SELECT id FROM ghost_tbl"
    res_ghost = sql_guard.check(ghost_sql, whitelist=snap.whitelist, ds_id=2)
    assert res_ghost.ok is False
    assert any("表 ghost_tbl 不在当前知识库允许范围内" in e for e in res_ghost.errors)


def test_sql_guard_duplicate_table_disambiguation_across_schemas(monkeypatch):
    """wj_pro_epmp.ac_org 与 wj_pro_ntwx.ac_org 同名不同列，校验绝不串列。"""
    snap = _multi_schema_snapshot()
    monkeypatch.setattr(sql_guard.schema_context, "get_snapshot", lambda ds_id=None: snap)

    good_sql = (
        "SELECT o1.id_path, o2.ntwx_code "
        "FROM wj_pro_epmp.ac_org o1 "
        "JOIN wj_pro_ntwx.ac_org o2 ON o1.id = o2.id"
    )
    res_good = sql_guard.check(good_sql, whitelist=snap.whitelist, ds_id=2)
    assert res_good.ok is True, res_good.errors

    # 把 wj_pro_epmp.ac_org 独有的 id_path 写到 wj_pro_ntwx.ac_org（o2）上必须报错
    bad_sql = (
        "SELECT o1.id_path, o2.id_path "
        "FROM wj_pro_epmp.ac_org o1 "
        "JOIN wj_pro_ntwx.ac_org o2 ON o1.id = o2.id"
    )
    res_bad = sql_guard.check(bad_sql, whitelist=snap.whitelist, ds_id=2)
    assert res_bad.ok is False
    assert any("wj_pro_ntwx.ac_org.id_path" in e for e in res_bad.errors)


def test_sql_guard_required_filter_cols_enforcement(monkeypatch):
    snap = _multi_schema_snapshot()
    monkeypatch.setattr(sql_guard.schema_context, "get_snapshot", lambda ds_id=None: snap)

    # 1) 未过滤 data_date/data_month（即使 SELECT 里选了）-> 拦截
    no_filter = (
        "SELECT t.cons_no, t.data_date, t.p_max "
        "FROM wj_pro_hbase.collection_load_curve_96_wide_spark t "
        "WHERE t.cons_no = '123456'"
    )
    res_fail = sql_guard.check(no_filter, whitelist=snap.whitelist, ds_id=2)
    assert res_fail.ok is False
    assert any(
        "大表 wj_pro_hbase.collection_load_curve_96_wide_spark 缺少必填过滤条件" in e
        and "data_date" in e
        and "data_month" in e
        for e in res_fail.errors
    )

    # 2) WHERE 命中 data_date -> 放行
    where_ok = (
        "SELECT t.cons_no, t.p_max "
        "FROM wj_pro_hbase.collection_load_curve_96_wide_spark t "
        "WHERE t.data_date = '2026-10-01'"
    )
    assert sql_guard.check(where_ok, whitelist=snap.whitelist, ds_id=2).ok is True

    # 3) JOIN ... ON 命中 data_month -> 放行
    join_on_ok = (
        "SELECT c.cons_no, t.p_max "
        "FROM wj_pro_epmp.m_c_cons c "
        "JOIN wj_pro_hbase.collection_load_curve_96_wide_spark t "
        "  ON c.cons_no = t.cons_no AND t.data_month = '202610'"
    )
    assert sql_guard.check(join_on_ok, whitelist=snap.whitelist, ds_id=2).ok is True

    # 4) 派生表外层 WHERE 命中 data_date -> 放行
    sub_ok = (
        "SELECT x.cons_no, x.p_max "
        "FROM (SELECT cons_no, data_date, p_max "
        "      FROM wj_pro_hbase.collection_load_curve_96_wide_spark) x "
        "WHERE x.data_date = '2026-10-01'"
    )
    assert sql_guard.check(sub_ok, whitelist=snap.whitelist, ds_id=2).ok is True


# ===========================================================================
# 4. example_admin / example_match / example_service
# ===========================================================================
def _sqlite_session_factory():
    """内存 SQLite 会话工厂，模拟平台库表结构（无外部 MySQL 依赖）。"""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE t_datasource (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name VARCHAR(64) NOT NULL,
                    db_type VARCHAR(16) NOT NULL DEFAULT 'mysql',
                    jdbc_url VARCHAR(512) NOT NULL,
                    username VARCHAR(64) NOT NULL,
                    password_enc VARCHAR(255) NOT NULL,
                    db_schema VARCHAR(64) NOT NULL,
                    read_only_checked INTEGER NOT NULL DEFAULT 0,
                    is_default INTEGER NOT NULL DEFAULT 0,
                    display_name VARCHAR(64),
                    sort_no INTEGER NOT NULL DEFAULT 0,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    exec_verify_mode VARCHAR(16),
                    last_sync_at DATETIME,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE t_table_dict (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ds_id INTEGER NOT NULL,
                    schema_name VARCHAR(64) NOT NULL DEFAULT '',
                    table_name VARCHAR(128) NOT NULL,
                    required_filter_cols VARCHAR(255),
                    table_comment VARCHAR(512),
                    business_name VARCHAR(255),
                    column_count INTEGER,
                    is_common INTEGER NOT NULL DEFAULT 0,
                    pool_status INTEGER NOT NULL DEFAULT 0,
                    source VARCHAR(16) NOT NULL DEFAULT 'SYNC',
                    sync_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE t_column_dict (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ds_id INTEGER NOT NULL,
                    table_name VARCHAR(128) NOT NULL,
                    column_name VARCHAR(128) NOT NULL,
                    data_type VARCHAR(64),
                    column_comment VARCHAR(512),
                    business_name VARCHAR(255),
                    ai_suggest VARCHAR(255),
                    review_status INTEGER NOT NULL DEFAULT 0,
                    is_enum INTEGER NOT NULL DEFAULT 0,
                    source VARCHAR(16) NOT NULL DEFAULT 'SYNC',
                    is_generated INTEGER NOT NULL DEFAULT 0,
                    is_deprecated INTEGER NOT NULL DEFAULT 0,
                    code_type VARCHAR(64),
                    code_type_source VARCHAR(16),
                    sync_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE t_sql_example (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ds_id INTEGER NOT NULL DEFAULT 1,
                    question VARCHAR(512) NOT NULL,
                    sql_text TEXT NOT NULL,
                    tables_used VARCHAR(512),
                    domain VARCHAR(64),
                    source VARCHAR(16) NOT NULL DEFAULT 'GENERATED',
                    verified INTEGER NOT NULL DEFAULT 0,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    usage_count INTEGER NOT NULL DEFAULT 0,
                    created_by VARCHAR(64),
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
    return sessionmaker(bind=engine)


def test_example_admin_extract_tables_and_auto_pooling():
    sql = (
        "SELECT c.cons_no, h.p_max, o.name "
        "FROM m_c_cons c "
        "JOIN wj_pro_hbase.collection_load_curve_96_wide_spark h ON c.cons_no = h.cons_no "
        "JOIN wj_pro_ntwx.ac_org o ON c.org_no = o.id"
    )
    extracted = example_admin._extract_tables(sql)  # noqa: SLF001
    assert extracted == {
        "m_c_cons",
        "wj_pro_hbase.collection_load_curve_96_wide_spark",
        "wj_pro_ntwx.ac_org",
    }

    Session = _sqlite_session_factory()
    with Session() as db:
        db.add(
            Datasource(
                id=2,
                name="epmp_multi",
                display_name="EPMP 多库",
                db_type="mysql",
                jdbc_url="mysql://127.0.0.1:3306/wj_pro_epmp",
                db_schema="wj_pro_epmp",
                username="ro",
                password_enc="x",
                enabled=1,
                is_default=1,
                sort_no=0,
            )
        )
        for tbl_name, schema_name in [
            ("wj_pro_epmp.m_c_cons", "wj_pro_epmp"),
            ("wj_pro_epmp.ac_org", "wj_pro_epmp"),
            ("wj_pro_ntwx.ac_org", "wj_pro_ntwx"),
            ("wj_pro_hbase.collection_load_curve_96_wide_spark", "wj_pro_hbase"),
        ]:
            db.add(
                TableDict(
                    ds_id=2,
                    schema_name=schema_name,
                    table_name=tbl_name,
                    pool_status=0,
                )
            )
            db.add(
                ColumnDict(
                    ds_id=2,
                    table_name=tbl_name,
                    column_name="id",
                    review_status=1,
                )
            )
        db.commit()

        info = example_admin._classify_example_tables(  # noqa: SLF001
            db, 2, [sql], apply=True
        )
        db.commit()

        assert sorted(info["poolAddedTables"]) == [
            "wj_pro_epmp.m_c_cons",
            "wj_pro_hbase.collection_load_curve_96_wide_spark",
            "wj_pro_ntwx.ac_org",
        ]
        assert info["missingTables"] == []

        # wj_pro_epmp.ac_org 未被该案例引用，仍应为 pool_status=0
        rows = {
            row.table_name: row.pool_status
            for row in db.query(TableDict).filter_by(ds_id=2).all()
        }
        assert rows["wj_pro_epmp.m_c_cons"] == 1
        assert rows["wj_pro_hbase.collection_load_curve_96_wide_spark"] == 1
        assert rows["wj_pro_ntwx.ac_org"] == 1
        assert rows["wj_pro_epmp.ac_org"] == 0


def test_dict_service_and_kb_api_multi_schema(monkeypatch):
    Session = _sqlite_session_factory()
    with Session() as db:
        db.add_all(
            [
                Datasource(
                    id=1,
                    name="demo",
                    display_name="示例库",
                    db_type="mysql",
                    jdbc_url="mysql://127.0.0.1:3306/demo_marketing",
                    db_schema="demo_marketing",
                    username="ro",
                    password_enc="x",
                    enabled=1,
                    is_default=0,
                    sort_no=0,
                ),
                Datasource(
                    id=2,
                    name="epmp",
                    display_name="营销多库",
                    db_type="mysql",
                    jdbc_url="mysql://127.0.0.1:3306/wj_pro_epmp",
                    db_schema="wj_pro_epmp",
                    username="ro",
                    password_enc="x",
                    enabled=1,
                    is_default=1,
                    sort_no=1,
                ),
            ]
        )
        db.add_all(
            [
                TableDict(
                    id=1, ds_id=1, schema_name="", table_name="c_khxx", business_name="客户", pool_status=1
                ),
                TableDict(
                    id=2, ds_id=2, schema_name="wj_pro_ntwx", table_name="wj_pro_ntwx.ac_org", business_name="农网组织", pool_status=1
                ),
                TableDict(
                    id=3, ds_id=2, schema_name="wj_pro_epmp", table_name="wj_pro_epmp.m_c_cons", business_name="客户档案", pool_status=1
                ),
                TableDict(
                    id=4,
                    ds_id=2,
                    schema_name="wj_pro_hbase",
                    table_name="wj_pro_hbase.collection_load_curve_96_wide_spark",
                    business_name="96点负荷曲线",
                    required_filter_cols="data_date,data_month",
                    pool_status=1,
                ),
            ]
        )
        db.add_all(
            [
                ColumnDict(ds_id=2, table_name="wj_pro_epmp.m_c_cons", column_name="cons_no", business_name="用户编号", review_status=1),
                ColumnDict(ds_id=2, table_name="wj_pro_hbase.collection_load_curve_96_wide_spark", column_name="data_date", business_name="数据日期", review_status=1),
            ]
        )
        db.commit()

    monkeypatch.setattr(dict_service, "PlatformSession", Session)
    monkeypatch.setattr(dict_service.schema_context, "refresh", lambda ds_id=None: None)
    monkeypatch.setattr(dict_service.schema_context, "get_snapshot", lambda ds_id=None: None)
    monkeypatch.setattr(kb_api, "PlatformSession", Session)
    monkeypatch.setattr(kb_api.app_config, "load_app_config", lambda: {"exec_verify_mode": "SCHEMA"})

    # 1) list_schemas：default_schema 排第一，其余字母序；单 Schema 返回 []
    assert dict_service.list_schemas(2) == ["wj_pro_epmp", "wj_pro_hbase", "wj_pro_ntwx"]
    assert dict_service.list_schemas(1) == []

    # 2) list_tables 按 schema_name 过滤 + 返回 schemaName/rawTableName/requiredFilterCols + size=1000
    tbls = dict_service.list_tables(ds_id=2, schema_name="wj_pro_hbase", size=1000)
    assert tbls["size"] == 1000
    assert tbls["total"] == 1
    item = tbls["list"][0]
    assert item["schemaName"] == "wj_pro_hbase"
    assert item["rawTableName"] == "collection_load_curve_96_wide_spark"
    assert item["requiredFilterCols"] == "data_date,data_month"

    # 3) update_table 更新 required_filter_cols
    updated = dict_service.update_table(4, required_filter_cols="data_date, org_no")
    assert updated["requiredFilterCols"] == "data_date,org_no"

    # 4) list_columns 按 schema_name 过滤
    cols = dict_service.list_columns(ds_id=2, schema_name="wj_pro_hbase")
    assert cols["total"] == 1
    assert cols["list"][0]["columnName"] == "data_date"

    # 5) public_tables & public_search_columns 按 schema_name 过滤
    pub_tbls = dict_service.public_tables(ds_id=2, schema_name="wj_pro_epmp")
    assert [t["tableName"] for t in pub_tbls["list"]] == ["wj_pro_epmp.m_c_cons"]
    assert pub_tbls["list"][0]["rawTableName"] == "m_c_cons"
    pub_cols = dict_service.public_search_columns(ds_id=2, schema_name="wj_pro_hbase")
    assert [c["columnName"] for c in pub_cols["list"]] == ["data_date"]

    # 6) GET /api/knowledge-bases 返回 schemas 和 schemaCount
    resp = kb_api.list_knowledge_bases(token=SimpleNamespace(role="USER", name="u"))
    payload = json.loads(resp.body)
    by_id = {kb["id"]: kb for kb in payload["data"]}
    assert by_id[2]["schemas"] == ["wj_pro_epmp", "wj_pro_hbase", "wj_pro_ntwx"]
    assert by_id[2]["schemaCount"] == 3
    assert by_id[1]["schemas"] == []
    assert by_id[1]["schemaCount"] == 0


def test_example_match_extract_referenced_columns_multi_schema_and_subqueries(monkeypatch):
    snap = _multi_schema_snapshot()
    monkeypatch.setattr(example_match.schema_context, "get_snapshot", lambda ds_id=None: snap)

    # 同时混用：历史裸表名 m_c_cons、带库名前缀的同名表 wj_pro_epmp.ac_org / wj_pro_ntwx.ac_org、
    # 跨库表 wj_pro_hbase.collection_load_curve_96_wide_spark，以及并行子查询复用别名 a
    sql = (
        "SELECT c.cons_no AS 户号, o1.name AS 营销单位, o2.ntwx_code AS 农网码, sub.p_max AS 最大负荷 "
        "FROM m_c_cons c "
        "JOIN wj_pro_epmp.ac_org o1 ON c.org_no = o1.id "
        "JOIN wj_pro_ntwx.ac_org o2 ON c.org_no = o2.id "
        "JOIN ("
        "  SELECT a.cons_no, MAX(a.p_max) AS p_max "
        "  FROM wj_pro_hbase.collection_load_curve_96_wide_spark a "
        "  WHERE a.data_date = '2026-10-01' "
        "  GROUP BY a.cons_no"
        ") sub ON sub.cons_no = c.cons_no"
    )
    refs = example_match.extract_referenced_columns(sql, ds_id=2)
    assert "wj_pro_epmp.m_c_cons" in refs
    assert {"id", "cons_no", "org_no"} <= refs["wj_pro_epmp.m_c_cons"]
    assert "wj_pro_epmp.ac_org" in refs
    assert {"id", "name"} <= refs["wj_pro_epmp.ac_org"]
    assert "wj_pro_ntwx.ac_org" in refs
    assert {"id", "ntwx_code"} <= refs["wj_pro_ntwx.ac_org"]
    assert "wj_pro_hbase.collection_load_curve_96_wide_spark" in refs
    assert {"id", "cons_no", "data_date", "p_max"} <= refs[
        "wj_pro_hbase.collection_load_curve_96_wide_spark"
    ]


def test_example_service_extract_tables_uses_sqlglot():
    row = SimpleNamespace(
        tables_used=None,
        sql_text=(
            "SELECT c.cons_no, h.p_max "
            "FROM wj_pro_epmp.m_c_cons c "
            "JOIN wj_pro_hbase.collection_load_curve_96_wide_spark h ON c.cons_no = h.cons_no"
        ),
    )
    tables = example_service._extract_tables(row)  # noqa: SLF001
    assert tables == [
        "wj_pro_epmp.m_c_cons",
        "wj_pro_hbase.collection_load_curve_96_wide_spark",
    ]


# ===========================================================================
# 5. join_graph
# ===========================================================================
def test_join_graph_qualified_tables_and_explicit_cross_schema(tmp_path):
    join_graph.clear_cache()

    # 1) 真实 seed/epmp/join-graph.json：传入带 wj_pro_epmp. 前缀的表 → 补全带前缀的桥接表与 ON 子句
    out, markdown, relations = join_graph.build_for_tables(
        {"wj_pro_epmp.m_c_mp": set(), "wj_pro_epmp.m_c_meter": set()},
        db_schema="wj_pro_epmp",
    )
    assert set(out) == {
        "wj_pro_epmp.m_c_mp",
        "wj_pro_epmp.m_c_meter",
        "wj_pro_epmp.m_c_meter_mp_rela",
    }
    assert {"mp_id", "meter_id"} <= out["wj_pro_epmp.m_c_meter_mp_rela"]
    assert "wj_pro_epmp.m_c_mp.id = wj_pro_epmp.m_c_meter_mp_rela.mp_id" in markdown
    assert "wj_pro_epmp.m_c_meter.id = wj_pro_epmp.m_c_meter_mp_rela.meter_id" in markdown
    assert "- wj_pro_epmp.m_c_mp：" in markdown
    assert len(relations) == 2

    # 2) 自定义图谱含显式跨 schema 边：不重复加前缀
    custom = {
        "dsSchema": "wj_pro_epmp",
        "relations": [
            {
                "leftTable": "m_c_cons",
                "rightTable": "wj_pro_hbase.collection_load_curve_96_wide_spark",
                "on": "m_c_cons.cons_no = wj_pro_hbase.collection_load_curve_96_wide_spark.cons_no",
                "cardinality": "1:N",
                "support": 5,
                "source": "manual",
            }
        ],
        "multiRowTables": {
            "wj_pro_hbase.collection_load_curve_96_wide_spark": "日负荷大表，按户汇总需先聚合"
        },
        "bridgeTables": [],
    }
    gpath = tmp_path / "cross-schema-graph.json"
    gpath.write_text(json.dumps(custom, ensure_ascii=False), encoding="utf-8")
    out2, md2, rels2 = join_graph.build_for_tables(
        {
            "wj_pro_epmp.m_c_cons": set(),
            "wj_pro_hbase.collection_load_curve_96_wide_spark": set(),
        },
        db_schema="wj_pro_epmp",
        graph_path=gpath,
    )
    assert len(rels2) == 1
    assert (
        "wj_pro_epmp.m_c_cons.cons_no = wj_pro_hbase.collection_load_curve_96_wide_spark.cons_no"
        in md2
    )
    assert "wj_pro_epmp.wj_pro_hbase" not in md2
    assert "cons_no" in out2["wj_pro_hbase.collection_load_curve_96_wide_spark"]
    join_graph.clear_cache()


# ===========================================================================
# 6. exec_verifier STRING_AGG rewrite for MySQL EXPLAIN
# ===========================================================================
def test_exec_verifier_string_agg_rewrite_only_for_explain(monkeypatch):
    fn = exec_verifier._prepare_sql_for_mysql_explain  # noqa: SLF001
    assert (
        fn("SELECT STRING_AGG(DISTINCT t.name, ',') FROM tbl t")
        == "SELECT GROUP_CONCAT(DISTINCT t.name) FROM tbl t"
    )
    assert (
        fn("SELECT STRING_AGG(t.name, ',') FROM tbl t")
        == "SELECT GROUP_CONCAT(t.name) FROM tbl t"
    )
    assert (
        fn("SELECT STRING_AGG(COALESCE(t.name, ''), ',') FROM tbl t")
        == "SELECT GROUP_CONCAT(COALESCE(t.name, '')) FROM tbl t"
    )
    assert (
        fn("SELECT STRING_AGG(t.name, '、') FROM tbl t")
        == "SELECT GROUP_CONCAT(t.name SEPARATOR '、') FROM tbl t"
    )
    # 字符串字面量内不改写
    literal_sql = "SELECT 'STRING_AGG(a, b)' AS note FROM tbl"
    assert fn(literal_sql) == literal_sql

    # explain() 内部改写但不修改调用方 SQL
    captured: list[str] = []

    def fake_fetch(sql_stmt: str, max_rows: int = 100, ds_id=None):
        captured.append(sql_stmt)
        return [], []

    monkeypatch.setattr(exec_verifier, "_fetch", fake_fetch)
    original = "SELECT STRING_AGG(DISTINCT c.cons_no, ',') FROM wj_pro_epmp.m_c_cons c;"
    res = exec_verifier.explain(original, ds_id=2)
    assert res.ok is True
    assert captured == ["EXPLAIN SELECT GROUP_CONCAT(DISTINCT c.cons_no) FROM wj_pro_epmp.m_c_cons c"]
    assert "STRING_AGG" in original  # 原 SQL 不受影响


# ===========================================================================
# 7. Migration 0009 + Model + Prompt Template
# ===========================================================================
def test_migration_0009_and_table_dict_model():
    mig_path = (
        PROJECT_ROOT / "server" / "alembic" / "versions" / "0009_table_schema_name.py"
    )
    assert mig_path.exists()
    spec = importlib.util.spec_from_file_location("mig_0009", mig_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    assert mod.revision == "0009_table_schema_name"
    assert mod.down_revision == "0008_sql_review"

    cols = set(TableDict.__table__.columns.keys())
    assert {"schema_name", "required_filter_cols"} <= cols
    idx_names = {idx.name for idx in TableDict.__table__.indexes}
    assert "idx_ds_schema" in idx_names


def test_prompt_epmp_v2_has_multi_schema_and_gaussdb_rules():
    sql_path = PROJECT_ROOT / "seed" / "epmp" / "prompt-epmp-v2.sql"
    templates = apply_epmp_prompts.parse_prompt_sql(sql_path.read_text(encoding="utf-8"))
    assert apply_epmp_prompts.validate_templates(templates) == []
    gen_content = templates[0]["content"]
    rep_content = templates[1]["content"]
    for content in (gen_content, rep_content):
        assert "库名.表名" in content
        assert "wj_pro_epmp.m_c_cons" in content
        assert "wj_pro_hbase.collection_load_curve_96_wide_spark" in content
        assert "wj_pro_epmp." in content
        assert "GaussDB" in content
        assert "SELECT DISTINCT" in content and "GROUP_CONCAT" in content
