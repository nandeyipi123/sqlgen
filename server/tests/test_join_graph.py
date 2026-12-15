"""O7：EPMP 表 JOIN 关系图谱测试。

覆盖：
- 运行时：`{m_c_mp, m_c_meter}` 自动补 `m_c_meter_mp_rela` 并输出两段 JOIN 路径；
  `{m_e_cons_prc_amt_arc, m_e_cat_prc}` 输出 para_vn+prc_code 双键；接触/证件/发电桥接；
  枢纽表只补跨连通分量、不把多行从表/普通父表乱补；ds1/无图谱零副作用；边数上限；
  Markdown 段格式；multiRowTables 防翻倍提示；真实盲测集 expectJoinTables 全覆盖。
- 构建纯函数：等值对挖掘（JOIN/WHERE/相关子查询/别名）、人工规则校验、
  自动边 support/阈值/唯一键推断基数/排除 m_p_code 与 m_c_meter↔m_c_mp 禁用直连、
  人工增删改保留、幂等。
- 真实 `seed/epmp/join-graph.json`：字段都在核心池且已审核；与构建脚本输出一致（防漂移）。
"""

import json
from pathlib import Path

import pytest
from sqlalchemy import select

from app.core.db import PlatformSession
from app.models import ColumnDict, TableDict
from app.services import join_graph
from app.tools import build_join_graph as builder

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GRAPH_PATH = PROJECT_ROOT / "seed" / "epmp" / "join-graph.json"
BLIND_PATH = PROJECT_ROOT / "seed" / "eval-questions-epmp-blind.jsonl"


@pytest.fixture(autouse=True)
def _clear_join_graph_cache():
    """每个测试前后清空图谱缓存，避免自定义图谱/文件变更互相影响。"""
    join_graph.clear_cache()
    yield
    join_graph.clear_cache()


def _write_graph(tmp_path: Path, data: dict, name: str = "join-graph-test.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


# ===========================================================================
# 一、运行时：真实图谱 `seed/epmp/join-graph.json`
# ===========================================================================
def test_bridge_mp_and_meter_adds_rela_and_two_edges():
    """{m_c_mp, m_c_meter} → 补桥接表 m_c_meter_mp_rela，输出两段 JOIN 路径。"""
    source = {"m_c_mp": set(), "m_c_meter": set()}
    out, markdown, relations = join_graph.build_for_tables(source, db_schema="epmp_mock")

    # 不改入参
    assert source == {"m_c_mp": set(), "m_c_meter": set()}
    # 只补桥接表，不把 m_c_cons / m_c_meter_read 等无关表塞进来
    assert set(out) == {"m_c_mp", "m_c_meter", "m_c_meter_mp_rela"}
    assert {"mp_id", "meter_id"} <= out["m_c_meter_mp_rela"]
    assert "id" in out["m_c_mp"] and "id" in out["m_c_meter"]

    assert markdown.startswith("## 表关联关系（JOIN 必须严格遵循，禁止臆造关联键）")
    bullets = [line for line in markdown.splitlines() if line.startswith("- ")]
    assert any("m_c_mp.id = m_c_meter_mp_rela.mp_id" in line for line in bullets)
    assert any("m_c_meter.id = m_c_meter_mp_rela.meter_id" in line for line in bullets)
    # 不允许直接给出 m_c_meter.mp_id 直连（备注里提到反模式不算）
    assert not any("m_c_meter.mp_id =" in line for line in bullets)
    assert "多行表防翻倍提示" in markdown

    assert len(relations) == 2
    assert all(item["bridge"] is True for item in relations)
    assert {item["leftTable"] for item in relations} | {
        item["rightTable"] for item in relations
    } == {"m_c_mp", "m_c_meter", "m_c_meter_mp_rela"}


def test_bridge_contact_and_cert_rela_chains():
    out, markdown, relations = join_graph.build_for_tables(
        {"m_c_cons": set(), "m_c_contact": set()}, db_schema="epmp_mock"
    )
    assert "m_c_cons_contact_rela" in out
    assert {"cons_id", "contact_id"} <= out["m_c_cons_contact_rela"]
    assert "m_c_cons.id = m_c_cons_contact_rela.cons_id" in markdown
    assert "m_c_cons_contact_rela.contact_id = m_c_contact.id" in markdown
    assert len(relations) == 2
    assert "m_c_cons_cert_rela" not in out  # 证件表不在 S，不补

    out2, markdown2, _ = join_graph.build_for_tables(
        ["m_c_cons", "m_c_cert"], db_schema="epmp_mock"
    )
    assert "m_c_cons_cert_rela" in out2
    assert "m_c_cons_cert_rela.cert_id = m_c_cert.id" in markdown2
    assert "m_c_cons_contact_rela" not in out2


def test_double_key_relation_para_vn_and_prc_code():
    out, markdown, relations = join_graph.build_for_tables(
        {"m_e_cons_prc_amt_arc": set(), "m_e_cat_prc": set()}, db_schema="epmp_mock"
    )
    assert "m_e_cons_prc_amt_arc.para_vn = m_e_cat_prc.para_vn" in markdown
    assert "m_e_cons_prc_amt_arc.prc_code = m_e_cat_prc.prc_code" in markdown
    assert "AND" in markdown
    assert {"para_vn", "prc_code"} <= out["m_e_cons_prc_amt_arc"]
    assert {"para_vn", "prc_code"} <= out["m_e_cat_prc"]
    assert len(relations) == 1
    assert relations[0]["bridge"] is False
    assert relations[0]["cardinality"] == "N:1"


def test_hub_bridge_only_when_disconnected():
    """台区经 m_c_mp 关联：客户+台区 → 补 m_c_mp；若已通过变压器连通 → 不补。"""
    out, markdown, relations = join_graph.build_for_tables(
        {"m_c_cons": set(), "m_g_tg": set()}, db_schema="epmp_mock"
    )
    assert "m_c_mp" in out
    assert any(item["bridge"] for item in relations)
    assert "m_c_cons.id = m_c_mp.cons_id" in markdown
    assert "m_c_mp.tg_id = m_g_tg.id" in markdown

    # 客户+变压器+台区：已通过 m_g_tran 连通，不再多补 m_c_mp（盲测 #10 场景）
    out2, markdown2, _ = join_graph.build_for_tables(
        {"m_c_cons": set(), "m_g_tran": set(), "m_g_tg": set()}, db_schema="epmp_mock"
    )
    assert "m_c_mp" not in out2
    assert set(out2) == {"m_c_cons", "m_g_tran", "m_g_tg"}
    assert "m_c_mp" not in markdown2


def test_hub_cons_connects_ar_flow_and_metering_point():
    """S={应收, 计量点}：无直接边 → 补客户枢纽 m_c_cons（应收.cons_no + 计量点.cons_id）。"""
    out, markdown, _ = join_graph.build_for_tables(
        {"m_a_rcvbl_flow": set(), "m_c_mp": set()}, db_schema="epmp_mock"
    )
    assert "m_c_cons" in out
    assert "m_c_cons.cons_no = m_a_rcvbl_flow.cons_no" in markdown
    assert "m_c_cons.id = m_c_mp.cons_id" in markdown


def test_bridge_generation_project_rela():
    out, markdown, _ = join_graph.build_for_tables(
        {"m_c_fc_gc": set(), "m_c_fc_proinfo": set()}, db_schema="epmp_mock"
    )
    assert "m_c_fc_proinfo_gc_rela" in out
    assert "m_c_fc_gc.id = m_c_fc_proinfo_gc_rela.gc_id" in markdown
    assert "m_c_fc_proinfo.id = m_c_fc_proinfo_gc_rela.proinfo_id" in markdown


def test_no_bridge_when_single_table_or_already_connected():
    # 单表：不注入任何东西（含防翻倍提示）
    out, markdown, relations = join_graph.build_for_tables(
        {"m_c_mp": set()}, db_schema="epmp_mock"
    )
    assert out == {"m_c_mp": set()} and markdown == "" and relations == []

    # 已连通：客户+计量点+台区 全部直接边可达 → 不额外补表
    out2, _, _ = join_graph.build_for_tables(
        {"m_c_cons": set(), "m_c_mp": set(), "m_g_tg": set()}, db_schema="epmp_mock"
    )
    assert set(out2) == {"m_c_cons", "m_c_mp", "m_g_tg"}


def test_multi_row_notes_only_when_multiple_tables():
    _, markdown, _ = join_graph.build_for_tables(
        {"m_c_cons": set(), "m_c_mp": set(), "m_c_meter": set()}, db_schema="epmp_mock"
    )
    assert "## 多行表防翻倍提示（1:N 从表请先聚合，避免行翻倍）" in markdown
    assert "- m_c_mp：" in markdown
    assert "- m_c_meter_read：" not in markdown  # 未在 S 中，不提示

    _, single_markdown, _ = join_graph.build_for_tables(
        {"m_c_mp": set()}, db_schema="epmp_mock"
    )
    assert "多行表防翻倍提示" not in single_markdown


def test_ds1_demo_and_unknown_schema_zero_side_effect():
    source = {"c_khxx": {"khbh", "khmc"}}
    out, markdown, relations = join_graph.build_for_tables(source, db_schema="demo_marketing")
    assert out == {"c_khxx": {"khbh", "khmc"}}
    assert out is not source
    assert markdown == "" and relations == []

    # 不传 db_schema 时按 ds_id 查 db_schema：ds1 = demo_marketing → 无图谱
    out2, markdown2, relations2 = join_graph.build_for_tables({"c_khxx": set()}, ds_id=1)
    assert out2 == {"c_khxx": set()} and markdown2 == "" and relations2 == []

    assert join_graph.get_graph("demo_marketing") is None
    assert join_graph.get_graph("epmp_mock") is not None
    assert join_graph.get_graph(None) is None
    assert join_graph.get_graph("no_such_schema") is None

    # 未知库/空输入/None
    assert join_graph.build_for_tables({"x": set()}, db_schema="epmp_mock")[1] == ""
    assert join_graph.build_for_tables({}, db_schema="epmp_mock") == ({}, "", [])
    assert join_graph.build_for_tables(None, db_schema="epmp_mock") == (None, "", [])


def test_custom_graph_relation_cap(tmp_path):
    """最多 20 条边（自定义小图谱，避免依赖真实数据规模）。"""
    relations = [
        {
            "leftTable": "t_hub",
            "rightTable": f"t_leaf_{index:02d}",
            "on": f"t_hub.id = t_leaf_{index:02d}.hub_id",
            "cardinality": "1:N",
            "support": index,
            "source": "manual",
            "keys": [{"left": "id", "right": "hub_id"}],
        }
        for index in range(25)
    ]
    graph_path = _write_graph(
        tmp_path,
        {"dsSchema": "cap_db", "relations": relations, "multiRowTables": {}, "bridgeTables": []},
    )
    tables = {"t_hub": set()} | {f"t_leaf_{index:02d}": set() for index in range(25)}
    out, markdown, selected = join_graph.build_for_tables(
        tables, db_schema="cap_db", graph_path=graph_path, max_relations=20
    )
    assert len(selected) == 20
    bullets = [line for line in markdown.splitlines() if line.startswith("- ")]
    assert len(bullets) == 20
    # support 大的优先保留
    kept = {item["on"] for item in selected}
    assert "t_hub.id = t_leaf_24.hub_id" in kept
    assert "t_hub.id = t_leaf_00.hub_id" not in kept


def test_custom_graph_without_bridge_tables_falls_back_to_rela_suffix(tmp_path):
    """未显式写 bridgeTables 时按 *_rela 命名约定识别桥接表。"""
    relations = [
        {
            "leftTable": "x_mp",
            "rightTable": "x_mp_meter_rela",
            "on": "x_mp.id = x_mp_meter_rela.mp_id",
            "cardinality": "1:N",
            "support": 3,
        },
        {
            "leftTable": "x_meter",
            "rightTable": "x_mp_meter_rela",
            "on": "x_meter.id = x_mp_meter_rela.meter_id",
            "cardinality": "1:N",
            "support": 3,
        },
    ]
    graph_path = _write_graph(
        tmp_path, {"dsSchema": "x_db", "relations": relations, "multiRowTables": {}}
    )
    out, markdown, selected = join_graph.build_for_tables(
        {"x_mp": set(), "x_meter": set()}, db_schema="x_db", graph_path=graph_path
    )
    assert "x_mp_meter_rela" in out
    assert "x_mp.id = x_mp_meter_rela.mp_id" in markdown
    assert "x_meter.id = x_mp_meter_rela.meter_id" in markdown
    assert len(selected) == 2


def test_empty_or_broken_graph_file_is_safe(tmp_path):
    empty_path = _write_graph(tmp_path, {"dsSchema": "empty_db", "relations": []}, "empty.json")
    assert join_graph.build_for_tables({"a": set(), "b": set()}, db_schema="empty_db", graph_path=empty_path) == (
        {"a": set(), "b": set()},
        "",
        [],
    )

    broken_path = tmp_path / "broken.json"
    broken_path.write_text("{not valid json", encoding="utf-8")
    out, markdown, relations = join_graph.build_for_tables(
        {"a": set(), "b": set()}, db_schema="broken_db", graph_path=broken_path
    )
    assert out == {"a": set(), "b": set()} and markdown == "" and relations == []

    missing_path = tmp_path / "nope.json"
    assert join_graph.build_for_tables({"a": set(), "b": set()}, db_schema="x", graph_path=missing_path)[1] == ""


def test_verified_false_relation_is_ignored(tmp_path):
    relations = [
        {
            "leftTable": "p",
            "rightTable": "q",
            "on": "p.id = q.p_id",
            "cardinality": "1:N",
            "support": 2,
            "verified": False,
        }
    ]
    graph_path = _write_graph(tmp_path, {"dsSchema": "vf_db", "relations": relations})
    out, markdown, _ = join_graph.build_for_tables(
        {"p": set(), "q": set()}, db_schema="vf_db", graph_path=graph_path
    )
    assert out == {"p": set(), "q": set()} and markdown == ""


# ===========================================================================
# 二、真实图谱 JSON：校验 + 盲测集覆盖
# ===========================================================================
def _db_core_and_reviewed():
    """读平台库 ds2 核心池表 + 已审核未弃用字段；DB 不可用时返回 None。"""
    try:
        with PlatformSession() as db:
            tables = {
                row.table_name.lower()
                for row in db.scalars(
                    select(TableDict).where(TableDict.ds_id == 2, TableDict.pool_status == 1)
                ).all()
            }
            if not tables:
                return None
            reviewed: dict[str, set[str]] = {}
            for row in db.scalars(select(ColumnDict).where(ColumnDict.ds_id == 2)).all():
                if row.review_status in (1, 3) and not row.is_deprecated:
                    reviewed.setdefault(row.table_name.lower(), set()).add(
                        row.column_name.lower()
                    )
    except Exception:  # noqa: BLE001 - DB 不可用则跳过 DB 校验
        return None
    return tables, reviewed


def test_real_graph_json_fields_are_core_and_reviewed():
    assert GRAPH_PATH.exists(), "缺少 seed/epmp/join-graph.json（运行 build_join_graph --apply 生成）"
    data = json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
    assert data["dsSchema"] == "epmp_mock"
    assert data["dsId"] == 2
    relations = data["relations"]
    assert len(relations) >= 40, f"图谱边太少：{len(relations)}"

    db_info = _db_core_and_reviewed()
    if db_info is None:
        pytest.skip("平台库无 ds2 字典数据，跳过核心池/审核字段校验")
    core_tables, reviewed = db_info

    seen_pairs: set[tuple[str, str]] = set()
    manual = auto = 0
    for relation in relations:
        left = relation["leftTable"]
        right = relation["rightTable"]
        assert left != right
        assert left not in {"m_p_code"} and right not in {"m_p_code"}, "m_p_code 不应进图谱"
        assert frozenset({left, right}) != frozenset({"m_c_meter", "m_c_mp"}), "禁用直连不得入图谱"
        assert left in core_tables, f"{left} 不在核心池"
        assert right in core_tables, f"{right} 不在核心池"
        keys = relation.get("keys") or []
        assert keys, f"{relation['on']} 缺少 keys"
        for key in keys:
            assert key["left"] in reviewed.get(left, set()), f"{left}.{key['left']} 未审核/不存在"
            assert key["right"] in reviewed.get(right, set()), f"{right}.{key['right']} 未审核/不存在"
        assert relation["verified"] is True
        assert relation["cardinality"] in ("N:1", "1:N", "1:1")
        assert isinstance(relation["support"], int) and relation["support"] >= 0
        assert relation["source"] in ("manual", "auto")
        pair = (left, right) if left <= right else (right, left)
        assert pair not in seen_pairs, f"重复表对：{pair}"
        seen_pairs.add(pair)
        if relation["source"] == "manual":
            manual += 1
        else:
            auto += 1

    assert manual >= 20 and auto >= 1
    multi_row = data["multiRowTables"]
    assert {"m_c_mp", "m_c_meter_read", "m_a_rcvbl_flow"} <= set(multi_row)
    bridge_tables = set(data["bridgeTables"])
    assert {"m_c_meter_mp_rela", "m_c_cons_contact_rela", "m_c_cons_cert_rela"} <= bridge_tables
    assert bridge_tables <= {r["leftTable"] for r in relations} | {
        r["rightTable"] for r in relations
    }
    # 人工规则里 support=0 的也应保留（依据 schema/规则的兜底）
    assert any(relation["source"] == "manual" and relation["support"] == 0 for relation in relations)
    assert data["meta"]["manualRelations"] == manual
    assert data["meta"]["autoRelations"] == auto
    assert data["meta"]["droppedManual"] == 0


def test_real_graph_covers_blind_set_join_tables():
    """盲测集 28 条：只给 expectTables（不含桥接表）时，图谱应补全所有 expectJoinTables。"""
    if not BLIND_PATH.exists():
        pytest.skip("缺少 seed/eval-questions-epmp-blind.jsonl（task-50）")
    items = [
        json.loads(line)
        for line in BLIND_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(items) >= 25
    lacks: list[tuple[int, list[str]]] = []
    for item in items:
        source = {table: set() for table in (item.get("expectTables") or [])}
        out, markdown, relations = join_graph.build_for_tables(source, db_schema="epmp_mock")
        covered = {table.lower() for table in out}
        wanted = [
            table.lower()
            for table in (item.get("expectJoinTables") or [])
            if table.lower() != "m_p_code"  # m_p_code 走模板规则 11，不进图谱
        ]
        missing = [table for table in wanted if table not in covered]
        if missing:
            lacks.append((item["id"], missing))
        if len(source) >= 2 and wanted and markdown:
            assert "## 表关联关系" in markdown
        # 输出表集合里不应混入与本题无关的多余表（桥接/枢纽除外）
        assert set(out) - set(source) <= set(json.loads(GRAPH_PATH.read_text(encoding="utf-8"))["bridgeTables"])
    assert lacks == [], f"盲测集 expectJoinTables 未被图谱覆盖：{lacks}"


def test_build_is_idempotent_against_committed_graph():
    """用当前 DB 案例 + examples-v2.sql + 人工规则重建，应与已提交图谱完全一致（可重复运行）。"""
    if not GRAPH_PATH.exists():
        pytest.skip("缺少 seed/epmp/join-graph.json")
    db_info = _db_core_and_reviewed()
    if db_info is None:
        pytest.skip("平台库无 ds2 字典数据，跳过重建幂等校验")
    core_tables, reviewed = db_info
    try:
        _, _, db_sqls = builder._load_db_context()  # noqa: SLF001 - 复用脚本加载逻辑
    except Exception:  # noqa: BLE001
        pytest.skip("读取 ds2 启用案例失败，跳过重建幂等校验")
    file_sqls = builder.load_examples_sql_from_file()
    sqls = list(dict.fromkeys([*db_sqls, *file_sqls]))
    unique_columns, indexed_columns = builder.load_key_evidence()
    committed = json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
    rebuilt = builder.build_graph(
        sqls,
        core_tables=core_tables,
        reviewed_columns=reviewed,
        unique_columns=unique_columns,
        indexed_columns=indexed_columns,
        existing_relations=committed["relations"],
    )
    # 幂等：相同输入再构建一次也完全一致
    rebuilt_again = builder.build_graph(
        sqls,
        core_tables=core_tables,
        reviewed_columns=reviewed,
        unique_columns=unique_columns,
        indexed_columns=indexed_columns,
        existing_relations=committed["relations"],
    )
    assert rebuilt == rebuilt_again
    # 与已提交文件一致（若手工改了人工规则/多行提示，需重跑 --apply 提交）
    assert rebuilt == committed, (
        "seed/epmp/join-graph.json 与构建脚本输出不一致；请运行 "
        "`uv run python -m app.tools.build_join_graph --apply` 重建并提交"
    )


# ===========================================================================
# 三、构建纯函数（不连 DB）
# ===========================================================================
def test_extract_join_pairs_aliases_where_and_correlated_subquery():
    owners = {
        "t1": {"id", "cons_no", "t3_id", "x", "flag", "id2"},
        "t2": {"id", "t1_id", "cons_no", "y"},
        "t3": {"id", "name"},
    }
    sql = (
        "SELECT a.x, b.y, (SELECT c.name FROM t3 c WHERE c.id = a.t3_id) AS extra "
        "FROM t1 a JOIN t2 b ON a.id = b.t1_id "
        "WHERE a.cons_no = b.cons_no AND a.flag = '1' AND a.id = a.id2"
    )
    pairs = builder.extract_join_pairs(sql, owners)
    assert pairs == {
        ("t1", "id", "t2", "t1_id"),
        ("t1", "cons_no", "t2", "cons_no"),
        ("t1", "t3_id", "t3", "id"),
    }
    # 解析失败/空 SQL → 空集合，不抛异常
    assert builder.extract_join_pairs("not a sql at all", owners) == set()
    assert builder.extract_join_pairs("", owners) == set()


def test_mine_pairs_counts_each_sql_once():
    sql_a = "SELECT 1 FROM t1 a JOIN t2 b ON a.id = b.t1_id WHERE a.id = b.t1_id"
    sql_b = "SELECT 1 FROM t1 a JOIN t2 b ON a.id = b.t1_id"
    key_counts, pair_support = builder.mine_pairs([sql_a, sql_b], {"t1": {"id"}, "t2": {"t1_id"}})
    assert key_counts[("t1", "id", "t2", "t1_id")] == 2
    assert pair_support[("t1", "t2")] == 2


def test_parse_keys_from_on_composite_and_reversed():
    assert builder.parse_keys_from_on(
        "m_e_cons_prc_amt_arc.para_vn = m_e_cat_prc.para_vn AND "
        "m_e_cons_prc_amt_arc.prc_code = m_e_cat_prc.prc_code",
        "m_e_cons_prc_amt_arc",
        "m_e_cat_prc",
    ) == [("para_vn", "para_vn"), ("prc_code", "prc_code")]
    # 反向写法也能归一到 (left_col, right_col)
    assert builder.parse_keys_from_on("b.x = a.y", "a", "b") == [("y", "x")]
    assert builder.parse_keys_from_on("a.x = b.y AND c.z = a.w", "a", "b") == [("x", "y")]


def _mini_catalog():
    core = {"t1", "t2", "t3", "t4", "m_p_code", "m_c_meter", "m_c_mp"}
    reviewed = {
        "t1": {"id", "org_no", "x"},
        "t2": {"id", "t1_id", "t3_id", "cons_no"},
        "t3": {"id", "name"},
        "t4": {"id", "t2_id"},
        "m_p_code": {"value", "name", "code_type"},
        "m_c_meter": {"id", "mp_id"},
        "m_c_mp": {"id"},
    }
    return core, reviewed


def test_build_graph_manual_auto_support_and_categories():
    core, reviewed = _mini_catalog()
    sqls = [
        "SELECT a.id FROM t1 a JOIN t2 b ON a.id = b.t1_id",
        "SELECT a.id FROM t1 a JOIN t2 b ON a.id = b.t1_id",
        "SELECT b.id FROM t2 b JOIN t3 c ON b.t3_id = c.id",
        "SELECT b.id FROM t2 b JOIN t3 c ON b.t3_id = c.id",
        # 只出现 1 次 → support 不足，不进自动边
        "SELECT d.id FROM t4 d JOIN t2 b ON d.t2_id = b.id",
    ]
    manual = [
        {
            "leftTable": "t1",
            "rightTable": "t2",
            "on": "t1.id = t2.t1_id",
            "cardinality": "1:N",
            "note": "人工规则",
        }
    ]
    graph = builder.build_graph(
        sqls,
        core_tables=core,
        reviewed_columns=reviewed,
        unique_columns={("t3", "id")},
        indexed_columns={("t1", "id"), ("t2", "t1_id"), ("t2", "t3_id"), ("t3", "id")},
        manual_rules=manual,
        multi_row_tables={"t2": "多行提示"},
    )
    by_pair = {(r["leftTable"], r["rightTable"]): r for r in graph["relations"]}
    # 人工：同表对以人工为准（support 仍按案例刷新为 2）
    assert ("t1", "t2") in by_pair
    manual_rel = by_pair[("t1", "t2")]
    assert manual_rel["source"] == "manual"
    assert manual_rel["cardinality"] == "1:N"
    assert manual_rel["note"] == "人工规则"
    assert manual_rel["support"] == 2
    assert manual_rel["keys"] == [{"left": "id", "right": "t1_id"}]
    assert manual_rel["keyIndexed"] is True
    # 自动：t2→t3，support=2，按唯一键推断 N:1（右 t3.id 唯一）
    assert ("t2", "t3") in by_pair
    auto_rel = by_pair[("t2", "t3")]
    assert auto_rel["source"] == "auto"
    assert auto_rel["support"] == 2
    assert auto_rel["keys"] == [{"left": "t3_id", "right": "id"}]
    assert auto_rel["cardinality"] == "N:1"
    assert "由 2 条启用案例提炼" in auto_rel["note"]
    # support=1 的 t4→t2 不进图谱
    assert ("t2", "t4") not in by_pair and ("t4", "t2") not in by_pair
    assert graph["meta"]["manualRelations"] == 1
    assert graph["meta"]["autoRelations"] == 1
    assert graph["meta"]["belowSupportTablePairs"] == 1
    assert graph["meta"]["droppedManual"] == 0
    assert graph["multiRowTables"] == {"t2": "多行提示"}
    assert graph["dsSchema"] == "epmp_mock" and graph["dsId"] == 2
    # 幂等：同输入再算一次完全一致
    again = builder.build_graph(
        sqls,
        core_tables=core,
        reviewed_columns=reviewed,
        unique_columns={("t3", "id")},
        indexed_columns={("t1", "id"), ("t2", "t1_id"), ("t2", "t3_id"), ("t3", "id")},
        manual_rules=manual,
        multi_row_tables={"t2": "多行提示"},
    )
    assert again == graph


def test_build_graph_validation_excludes_bad_rules_and_tables():
    core, reviewed = _mini_catalog()
    manual = [
        # 表不在核心池
        {"leftTable": "t1", "rightTable": "ghost", "on": "t1.id = ghost.x"},
        # 字段未审核 / 不存在
        {"leftTable": "t1", "rightTable": "t2", "on": "t1.org_no = t2.ghost_col"},
        # 合法
        {"leftTable": "t1", "rightTable": "t2", "on": "t1.id = t2.t1_id", "note": "ok"},
    ]
    sqls = [
        # m_p_code 不进图谱
        "SELECT 1 FROM t2 b JOIN m_p_code p ON p.value = b.t3_id",
        "SELECT 1 FROM t2 b JOIN m_p_code p ON p.value = b.t3_id",
        # 禁用直连 m_c_meter↔m_c_mp 不进图谱
        "SELECT 1 FROM m_c_meter a JOIN m_c_mp b ON a.mp_id = b.id",
        "SELECT 1 FROM m_c_meter a JOIN m_c_mp b ON a.mp_id = b.id",
    ]
    graph = builder.build_graph(
        sqls, core_tables=core, reviewed_columns=reviewed, manual_rules=manual
    )
    assert [r["on"] for r in graph["relations"]] == ["t1.id = t2.t1_id"]
    assert graph["meta"]["droppedManual"] == 2
    assert graph["meta"]["excludedTablePairs"] == 1
    assert graph["meta"]["bannedTablePairs"] == 1
    assert graph["meta"]["autoRelations"] == 0

    # 人工规则全部无效 → CLI 会拒绝写入（droppedManual > 0）
    bad = builder.build_graph(
        [], core_tables=core, reviewed_columns=reviewed,
        manual_rules=[{"leftTable": "t1", "rightTable": "ghost", "on": "t1.id = ghost.x"}],
    )
    assert bad["meta"]["droppedManual"] == 1 and bad["relations"] == []


def test_build_graph_preserves_manual_edits_and_verified_false():
    core, reviewed = _mini_catalog()
    sqls = [
        "SELECT a.id FROM t1 a JOIN t2 b ON a.id = b.t1_id",
        "SELECT a.id FROM t1 a JOIN t2 b ON a.id = b.t1_id",
        "SELECT b.id FROM t2 b JOIN t3 c ON b.t3_id = c.id",
        "SELECT b.id FROM t2 b JOIN t3 c ON b.t3_id = c.id",
    ]
    # 人工改过 t1-t2 的备注/基数；并把自动边 t2-t3 手工禁用（verified=false）→ 不得被自动补回
    existing = [
        {
            "leftTable": "t1",
            "rightTable": "t2",
            "on": "t1.id = t2.t1_id",
            "cardinality": "1:1",
            "note": "人工改过的备注",
            "support": 99,
            "verified": True,
            "source": "manual",
            "keys": [{"left": "id", "right": "t1_id"}],
        },
        {
            "leftTable": "t2",
            "rightTable": "t3",
            "on": "t2.t3_id = t3.id",
            "cardinality": "N:1",
            "note": "人工禁用",
            "support": 2,
            "verified": False,
            "source": "manual",
            "keys": [{"left": "t3_id", "right": "id"}],
        },
    ]
    graph = builder.build_graph(
        sqls,
        core_tables=core,
        reviewed_columns=reviewed,
        existing_relations=existing,
        manual_rules=[],
    )
    by_pair = {(r["leftTable"], r["rightTable"]): r for r in graph["relations"]}
    # 人工改动保留；support 按案例证据刷新（2 条）；人工 support 99 只在无案例证据时保留
    assert by_pair[("t1", "t2")]["note"] == "人工改过的备注"
    assert by_pair[("t1", "t2")]["cardinality"] == "1:1"
    assert by_pair[("t1", "t2")]["support"] == 2
    # 被人工禁用的 t2-t3：既不在图谱，也不会被自动边补回
    assert ("t2", "t3") not in by_pair
    assert graph["meta"]["autoRelations"] == 0
    assert graph["meta"]["droppedManual"] == 0

    # 人工新增一条无案例证据的关系 → support 保留人工值
    extra = [
        {
            "leftTable": "t2",
            "rightTable": "t4",
            "on": "t2.id = t4.t2_id",
            "cardinality": "1:N",
            "note": "人工新增",
            "support": 7,
            "verified": True,
            "source": "manual",
            "keys": [{"left": "id", "right": "t2_id"}],
        }
    ]
    graph2 = builder.build_graph(
        [], core_tables=core, reviewed_columns=reviewed, existing_relations=extra, manual_rules=[]
    )
    assert graph2["relations"][0]["support"] == 7
