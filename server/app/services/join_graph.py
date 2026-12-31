"""O7：EPMP 表 JOIN 关系图谱（运行时服务）。

职责（与离线构建脚本 `app/tools/build_join_graph.py` 配套）：
- 按 `db_schema` 加载 `seed/epmp/join-graph.json`；没有图谱的库（如 demo_marketing / ds1）
  自动返回空，**零副作用**；
- 给定本次要注入 prompt 的表集合 `S`（通常 = 案例闭包 ∪ 缺失列反查 ∪ 口径关联表 ∪ 常驻表）：
  - 抽取 **直接边**：两端都在 S 的已验证关系；
  - **1 跳桥接表补全**：中间表 M（在核心池/图谱内）同时连接 S 中两张不同表 A、B，
    且 A、B 之间没有直接已验证边 → 自动把 M 及关联键字段加入 `table_columns`，
    并纳入 A—M、M—B 两段边（如 {m_c_mp, m_c_meter} → 补 m_c_meter_mp_rela）；
  - 对 `multiRowTables`（1:N 从表）附带防翻倍提示；
  - 渲染紧凑 Markdown 段（≤20 条边，约 150~400 tokens）；
- 返回给后端集成用的稳定 API：

    from app.services.join_graph import build_for_tables
    new_table_columns, markdown_text, relations = build_for_tables(table_columns, ds_id)

  - `table_columns`: `{表名: set(字段名)}`（也接受 list/set 表名）；传 `None` → 原样返回 `(None, "", [])`；
    **不修改入参**，返回新 dict（含桥接表 + 各关系关联键字段）；
  - `markdown_text`: 无图谱/无命中时为 `""`，否则以
    `## 表关联关系（JOIN 必须严格遵循，禁止臆造关联键）` 开头，建议直接拼在 `schema_text` 末尾；
  - `relations`: `list[dict]`（JSON 友好；`bridge=True` 表示 1 跳补入的桥接边），供日志/断言。

设计约定：
- `m_p_code`（通用代码表）不进图谱：枚举翻译统一走 GENERATE 模板规则 11
  `LEFT JOIN m_p_code ON code_type='...' AND value=<表>.<字段>`；
- `m_c_meter ↔ m_c_mp` 的错误直连（`m_c_meter.mp_id`）已在构建期排除，必须经 `m_c_meter_mp_rela`；
- 图谱文件人工可增删改：关系可带 `keys: [{left, right}]`（缺省时从 `on` 解析），
  `verified: false` 的关系会被运行时忽略；`source: "manual"` 的关系在重建时会被保留；
- 1 跳桥接只补图谱 `bridgeTables` 声明的表：
  - 指定桥接表（`*_rela`，如 `m_c_meter_mp_rela` / `m_c_cons_contact_rela` / `m_c_fc_gn_mp_rela`）：
    S 中两张表无直接边时补入（如 {m_c_mp, m_c_meter} → 补 m_c_meter_mp_rela）；
  - 枢纽表（`m_c_mp` / `m_c_cons` / `m_c_meter`）：仅当它能连接**跨连通分量**的 S 表、
    且无 `*_rela` 指定桥接时补入（如 S 含 客户+台区 时补 m_c_mp）；
  - 其它表（多行从表 `m_c_meter_read`、父表 `m_a_pay_flow` 等）不会被自动补入。
"""

from __future__ import annotations

import json
import logging
import re
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from app.services.schema_utils import bare_table_name, is_multi_schema, split_table_name

logger = logging.getLogger(__name__)

# server/app/services/join_graph.py -> 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_GRAPH_PATH = PROJECT_ROOT / "seed" / "epmp" / "join-graph.json"
# 容器内 `COPY app ./app` 时也随包打包的一份图谱（生产部署回退用）
PACKAGED_GRAPH_PATH = Path(__file__).resolve().parents[1] / "data" / "epmp-join-graph.json"

# 单次最多展示的边数（约 150~300 tokens；实测 20 条约 300~450 tokens）
MAX_RELATIONS = 20
# 1 跳桥接最多补几张中间表（防预算爆炸）
MAX_BRIDGE_TABLES = 5
# 多行表防翻倍提示最多输出几条
MAX_MULTI_ROW_NOTES = 8

JOIN_SECTION_TITLE = "## 表关联关系（JOIN 必须严格遵循，禁止臆造关联键）"
MULTI_ROW_SECTION_TITLE = "## 多行表防翻倍提示（1:N 从表请先聚合，避免行翻倍）"

# 从 on 解析关联键的兜底正则（人工编辑 JSON 未写 keys 时用；支持可选 schema. 前缀）
_KEY_EQ_RE = re.compile(
    r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)\.([A-Za-z_]\w*)\s*=\s*"
    r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)\.([A-Za-z_]\w*)"
)


@dataclass
class JoinRelation:
    """图谱里的一条表间关系（无向表对 + 有向关联键）。"""

    left_table: str
    right_table: str
    on: str
    cardinality: str = "N:1"
    note: str = ""
    support: int = 0
    verified: bool = True
    keys: list[tuple[str, str]] = field(default_factory=list)
    source: str = "manual"

    def __post_init__(self) -> None:
        self.left_table = self.left_table.lower()
        self.right_table = self.right_table.lower()
        self.keys = [(str(l).lower(), str(r).lower()) for l, r in self.keys]
        if not self.keys:
            self.keys = _parse_keys_from_on(self.on, self.left_table, self.right_table)

    @property
    def pair(self) -> tuple[str, str]:
        """无序表对（字典序），用于唯一性/去重。"""
        return (
            (self.left_table, self.right_table)
            if self.left_table <= self.right_table
            else (self.right_table, self.left_table)
        )

    def other_table(self, table: str) -> str:
        return self.right_table if table == self.left_table else self.left_table

    def to_prompt_dict(self, *, bridge: bool = False) -> dict:
        return {
            "leftTable": self.left_table,
            "rightTable": self.right_table,
            "on": self.on,
            "cardinality": self.cardinality,
            "note": self.note,
            "support": self.support,
            "verified": self.verified,
            "source": self.source,
            "keys": [{"left": left, "right": right} for left, right in self.keys],
            "bridge": bridge,
        }


@dataclass
class JoinGraph:
    """一个知识库（db_schema）的 JOIN 图谱。"""

    ds_schema: str
    relations: list[JoinRelation] = field(default_factory=list)
    multi_row_tables: dict[str, str] = field(default_factory=dict)
    # 允许 1 跳桥接的中间表（纯关系表：*_rela）；只有这些表会被自动补入
    bridge_tables: set[str] = field(default_factory=set)
    # 邻接表：table.lower() -> [该表参与的关系]
    adjacency: dict[str, list[JoinRelation]] = field(default_factory=dict)
    # 图谱里已有的直接关系表对（无序）
    relation_pairs: set[tuple[str, str]] = field(default_factory=set)
    # 兼容的库名集合（dsSchema + dsSchemas；epmp_mock / epmp 均命中）
    ds_schemas: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.ds_schema = (self.ds_schema or "").lower()
        normalized_schemas = {
            str(schema).strip().lower()
            for schema in (self.ds_schemas or set())
            if str(schema).strip()
        }
        if self.ds_schema:
            normalized_schemas.add(self.ds_schema)
        self.ds_schemas = normalized_schemas
        self.multi_row_tables = {
            str(table).lower(): str(note)
            for table, note in (self.multi_row_tables or {}).items()
            if str(note).strip()
        }
        self.bridge_tables = {str(table).lower() for table in (self.bridge_tables or set())}
        adjacency: dict[str, list[JoinRelation]] = {}
        pairs: set[tuple[str, str]] = set()
        for relation in self.relations:
            adjacency.setdefault(relation.left_table, []).append(relation)
            adjacency.setdefault(relation.right_table, []).append(relation)
            pairs.add(relation.pair)
        self.adjacency = adjacency
        self.relation_pairs = pairs


def _parse_keys_from_on(on: str, left_table: str, right_table: str) -> list[tuple[str, str]]:
    """从 `left.col = right.col [AND ...]` 里解析 (left_col, right_col)；解析不到返回 []。"""
    keys: list[tuple[str, str]] = []
    for t1, c1, t2, c2 in _KEY_EQ_RE.findall(on or ""):
        t1, t2 = t1.lower(), t2.lower()
        c1, c2 = c1.lower(), c2.lower()
        if t1 == left_table and t2 == right_table:
            keys.append((c1, c2))
        elif t1 == right_table and t2 == left_table:
            keys.append((c2, c1))
    return keys


def _relation_from_dict(raw: dict, ds_schema: str = "") -> JoinRelation | None:
    """把 JSON 里的 relation dict 转成 JoinRelation；字段不全返回 None。"""
    if not isinstance(raw, dict):
        return None
    left = str(raw.get("leftTable") or raw.get("left_table") or "").strip().lower()
    right = str(raw.get("rightTable") or raw.get("right_table") or "").strip().lower()
    on = str(raw.get("on") or raw.get("joinOn") or "").strip()
    if not left or not right or not on or left == right:
        return None
    keys: list[tuple[str, str]] = []
    raw_keys = raw.get("keys")
    if isinstance(raw_keys, list):
        for item in raw_keys:
            if isinstance(item, dict):
                left_col = str(item.get("left") or "").strip().lower()
                right_col = str(item.get("right") or "").strip().lower()
                if left_col and right_col:
                    keys.append((left_col, right_col))
            elif isinstance(item, (list, tuple)) and len(item) == 2:
                keys.append((str(item[0]).lower(), str(item[1]).lower()))
    if not keys:
        keys = _parse_keys_from_on(on, left, right)
    return JoinRelation(
        left_table=left,
        right_table=right,
        on=on,
        cardinality=str(raw.get("cardinality") or "N:1").strip(),
        note=str(raw.get("note") or "").strip(),
        support=int(raw.get("support") or 0),
        verified=raw.get("verified", True) is not False,
        keys=keys,
        source=str(raw.get("source") or "manual").strip() or "manual",
    )


def _read_graph_file(path: Path) -> JoinGraph | None:
    """读取一个 join-graph JSON 文件；不存在/非法返回 None（不抛异常）。"""
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - 图谱坏了不能让生成流程挂
        logger.warning("读取 JOIN 图谱失败（%s），本次不注入图谱", path, exc_info=True)
        return None
    if not isinstance(data, dict):
        logger.warning("JOIN 图谱格式非法（%s）：顶层应为对象", path)
        return None
    relations: list[JoinRelation] = []
    raw_relations = data.get("relations") or []
    if isinstance(raw_relations, list):
        for raw in raw_relations:
            relation = _relation_from_dict(raw)
            if relation is None:
                logger.warning("JOIN 图谱跳过非法关系：%r", str(raw)[:120])
                continue
            if not relation.verified:
                continue
            relations.append(relation)
    multi_row = data.get("multiRowTables") or data.get("multi_row_tables") or {}
    raw_bridge = data.get("bridgeTables", data.get("bridge_tables"))
    if raw_bridge is None:
        # 未显式配置时按命名约定兜底：纯关系表（*_rela）才允许当 1 跳桥接
        used_tables = {relation.left_table for relation in relations} | {
            relation.right_table for relation in relations
        }
        bridge_tables = {table for table in used_tables if table.endswith("_rela")}
    elif isinstance(raw_bridge, list):
        bridge_tables = {str(table).lower() for table in raw_bridge if str(table).strip()}
    else:
        bridge_tables = set()
    raw_schema = str(data.get("dsSchema") or data.get("ds_schema") or "")
    raw_schemas = data.get("dsSchemas") or data.get("ds_schemas")
    schemas: set[str] = set()
    if raw_schema.strip():
        schemas.add(raw_schema.strip())
    if isinstance(raw_schemas, list):
        schemas.update(
            str(schema).strip() for schema in raw_schemas if str(schema).strip()
        )
    elif isinstance(raw_schemas, str) and raw_schemas.strip():
        schemas.add(raw_schemas.strip())
    graph = JoinGraph(
        ds_schema=raw_schema,
        relations=relations,
        multi_row_tables=multi_row if isinstance(multi_row, dict) else {},
        bridge_tables=bridge_tables,
        ds_schemas={schema.lower() for schema in schemas},
    )
    return graph


# 文件级缓存：{绝对路径: JoinGraph | None}；`clear_cache()` 可重置（测试/热更新用）
_GRAPH_CACHE: dict[str, JoinGraph | None] = {}
_CACHE_LOCK = threading.Lock()


def clear_cache() -> None:
    """清空图谱文件缓存（人工改完 join-graph.json 后调用，或进程重启）。"""
    with _CACHE_LOCK:
        _GRAPH_CACHE.clear()


def _default_graph_path() -> Path:
    """默认图谱路径：优先项目 seed 文件，容器内回退到随 app 打包的副本。"""
    if DEFAULT_GRAPH_PATH.exists():
        return DEFAULT_GRAPH_PATH
    if PACKAGED_GRAPH_PATH.exists():
        return PACKAGED_GRAPH_PATH
    return DEFAULT_GRAPH_PATH


def get_graph(
    db_schema: str | None,
    *,
    path: Path | str | None = None,
    table_names: Iterable[str] | None = None,
) -> JoinGraph | None:
    """按 db_schema 取图谱；没有对应图谱/没有该库返回 None（零副作用）。

    匹配优先级：
    1. `db_schema.lower() in graph.ds_schemas`（dsSchema / dsSchemas）；
    2. 未命中但调用方传入的当前库表集合同时包含 m_c_cons 与 m_p_code，
       且 db_schema 不是 demo_marketing → 允许匹配 EPMP 图谱
       （兼容生产真实库名，且保证 ds_id=1 / demo_marketing 零副作用）。
    """
    if not db_schema:
        return None
    file_path = Path(path) if path is not None else _default_graph_path()
    cache_key = str(file_path.resolve())
    with _CACHE_LOCK:
        if cache_key not in _GRAPH_CACHE:
            _GRAPH_CACHE[cache_key] = _read_graph_file(file_path)
        graph = _GRAPH_CACHE[cache_key]
    if graph is None:
        return None
    schema_lower = str(db_schema).strip().lower()
    if not schema_lower:
        return None
    if schema_lower in graph.ds_schemas:
        return graph
    if schema_lower == "wj_pro_epmp" and (graph.ds_schemas & {"epmp_mock", "epmp"}):
        return graph
    if (
        table_names
        and schema_lower != "demo_marketing"
        and graph.ds_schemas & {"epmp_mock", "epmp"}
    ):
        table_set = {
            bare_table_name(str(name)).lower()
            for name in table_names
            if str(name).strip()
        }
        if {"m_c_cons", "m_p_code"} <= table_set:
            return graph
    return None


def _resolve_db_schema(ds_id: int | None) -> str:
    """由 ds_id 取 db_schema（延迟 import，避免与 schema_context 循环依赖）。"""
    if ds_id is None:
        return ""
    try:
        from app.services.schema_context import schema_context

        return str(schema_context.get_db_schema(ds_id) or "")
    except Exception:  # noqa: BLE001 - 取不到 schema 就不注入图谱
        logger.warning("取知识库 %s 的 db_schema 失败，本次不注入 JOIN 图谱", ds_id, exc_info=True)
        return ""


def _resolve_core_tables(ds_id: int | None) -> list[str]:
    """由 ds_id 取当前知识库的核心池表名（延迟 import，失败返回空列表）。"""
    if ds_id is None:
        return []
    try:
        from app.services.schema_context import schema_context

        snapshot = schema_context.get_snapshot(ds_id)
        if snapshot is None:
            return []
        return [
            table.table_name
            for table in snapshot.tables
            if table.pool_status == 1 and table.columns
        ]
    except Exception:  # noqa: BLE001 - 核心表集合仅用于兼容匹配，失败不影响主流程
        logger.warning("取知识库 %s 核心表集合失败", ds_id, exc_info=True)
        return []


def _normalize_table_columns(
    table_columns: Mapping[str, Iterable[str]] | Iterable[str],
) -> dict[str, set[str]]:
    """把入参统一成 `{表名: set(字段名)}` 的新 dict（不改入参）。"""
    normalized: dict[str, set[str]] = {}
    if isinstance(table_columns, Mapping):
        for table, columns in table_columns.items():
            name = str(table).strip()
            if not name:
                continue
            normalized[name] = {str(column) for column in (columns or []) if str(column).strip()}
        return normalized
    for table in table_columns or []:
        name = str(table).strip()
        if name:
            normalized.setdefault(name, set())
    return normalized


def _select_relations(
    graph: JoinGraph,
    tables_lower: set[str],
    *,
    max_relations: int,
    max_bridge_tables: int,
) -> tuple[list[tuple[JoinRelation, bool]], list[str]]:
    """选出要展示的边：直接边 + 1 跳桥接边。

    桥接规则（`bridgeTables` 里的表才会被自动补入，分两类）：
    - **指定桥接表**（`*_rela`，如 m_c_meter_mp_rela / m_c_cons_contact_rela /
      m_c_fc_gn_mp_rela）：只要它在 S 中至少连了 2 张表、且其中存在无直接边的表对
      → 补入 M + 两段边（专门用于连接"本应经桥接表"的表对，如 m_c_mp ↔ m_c_meter）；
    - **枢纽表（hub，如 m_c_mp / m_c_cons / m_c_meter）**：仅当它能连接**跨连通分量**的
      S 表（即这些表在直接边子图里还没连通）、且该表对既无直接边也无 `*_rela` 指定桥接时
      → 补入 M（如 S 含 客户+台区 时补 m_c_mp；S 含 应收+计量点 时补 m_c_cons）；
      已通过 S 内其它表连通时不再多补，避免无关表/多行从表被塞进 prompt。

    返回 `([(relation, is_bridge), ...], bridge_tables)`；边数 ≤ max_relations。
    """
    direct: list[JoinRelation] = []
    for relation in graph.relations:
        if relation.left_table in tables_lower and relation.right_table in tables_lower:
            direct.append(relation)
    direct_pairs = {relation.pair for relation in direct}

    # 直接边子图的连通分量（union-find），用于判断 hub 是否真的在"补连通"
    parent = {table: table for table in tables_lower}

    def find(table: str) -> str:
        while parent[table] != table:
            parent[table] = parent[parent[table]]
            table = parent[table]
        return table

    def union(left: str, right: str) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    for relation in direct:
        union(relation.left_table, relation.right_table)

    rela_candidates: list[tuple[int, int, str, list[JoinRelation]]] = []
    hub_candidates_raw: list[tuple[int, int, str, list[JoinRelation], list[tuple[str, str]]]] = []
    designated_pairs: set[tuple[str, str]] = set()

    for middle in sorted(graph.adjacency):
        if middle in tables_lower or middle not in graph.bridge_tables:
            # 只把图谱声明的桥接/枢纽表当 1 跳补全候选
            continue
        rels_to_s = [
            relation
            for relation in graph.adjacency[middle]
            if relation.other_table(middle) in tables_lower
        ]
        neighbor_tables = sorted({relation.other_table(middle) for relation in rels_to_s})
        if len(neighbor_tables) < 2:
            continue
        missing_pairs = [
            (first, second)
            for index, first in enumerate(neighbor_tables)
            for second in neighbor_tables[index + 1 :]
            if (first, second) not in direct_pairs
        ]
        if not missing_pairs:
            continue
        support = sum(relation.support for relation in rels_to_s)
        if middle.endswith("_rela"):
            designated_pairs.update(missing_pairs)
            rela_candidates.append((support, len(neighbor_tables), middle, rels_to_s))
        else:
            hub_candidates_raw.append(
                (support, len(neighbor_tables), middle, rels_to_s, missing_pairs)
            )

    hub_candidates: list[tuple[int, int, str, list[JoinRelation]]] = []
    for support, _count, middle, rels_to_s, missing_pairs in hub_candidates_raw:
        unresolved = [
            (first, second)
            for first, second in missing_pairs
            if (first, second) not in designated_pairs
            and find(first) != find(second)  # 已被 S 内其它表连通 → 不补
        ]
        if not unresolved:
            continue
        hub_candidates.append((support, len(unresolved), middle, rels_to_s))

    candidates: list[tuple[int, int, int, str, list[JoinRelation]]] = [
        (0, support, count, middle, rels_to_s)
        for support, count, middle, rels_to_s in rela_candidates
    ]
    candidates.extend(
        (1, support, count, middle, rels_to_s)
        for support, count, middle, rels_to_s in hub_candidates
    )
    # 指定桥接（*_rela）优先；同类按证据数、连接表数、表名排序（确定性）
    candidates.sort(key=lambda item: (item[0], -item[1], -item[2], item[3]))
    selected_bridges = candidates[: max(max_bridge_tables, 0)]

    bridge_edges: list[JoinRelation] = []
    bridge_tables: list[str] = []
    for _kind, _support, _count, middle, rels_to_s in selected_bridges:
        bridge_tables.append(middle)
        bridge_edges.extend(rels_to_s)

    def _sort_key(relation: JoinRelation) -> tuple:
        # 人工高危规则优先，其次证据多的，再按 on 文本保证确定性
        return (0 if relation.source == "manual" else 1, -relation.support, relation.on)

    bridge_edges.sort(key=_sort_key)
    direct.sort(key=_sort_key)

    ordered: list[tuple[JoinRelation, bool]] = [(relation, True) for relation in bridge_edges]
    ordered.extend((relation, False) for relation in direct)
    return ordered[: max(max_relations, 0)], bridge_tables


def _render_markdown(
    selected: list[tuple[JoinRelation, bool]],
    multi_notes: list[tuple[str, str]],
) -> str:
    """渲染紧凑 Markdown 段（无内容返回空串）。"""
    if not selected and not multi_notes:
        return ""
    lines: list[str] = []
    if selected:
        lines.append(JOIN_SECTION_TITLE)
        for relation, _is_bridge in selected:
            suffix = relation.cardinality or ""
            if relation.note:
                suffix = f"{suffix}；{relation.note}" if suffix else relation.note
            bullet = f"- {relation.on}"
            if suffix:
                bullet += f"（{suffix}）"
            lines.append(bullet)
    if multi_notes:
        if lines:
            lines.append("")
        lines.append(MULTI_ROW_SECTION_TITLE)
        lines.append("> 仅涉及汇总金额/电量或要求每户一行时需先聚合；明细逐行台账直接 JOIN，无需强行套 GROUP BY。")
        for table, note in multi_notes:
            lines.append(f"- {table}：{note}")
    return "\n".join(lines)


def _detect_qual_prefix(table_names: Iterable[str], db_schema: str) -> str:
    """当输入表名含 `schema.` 前缀时，确定图谱里裸表名应映射到的默认 schema 前缀。"""
    input_schemas = {
        split_table_name(str(name))[0].lower()
        for name in table_names
        if "." in str(name)
    }
    input_schemas.discard("")
    schema_lower = (db_schema or "").strip().lower()
    if schema_lower and schema_lower in input_schemas:
        return schema_lower
    if len(input_schemas) == 1:
        return next(iter(input_schemas))
    if "wj_pro_epmp" in input_schemas:
        return "wj_pro_epmp"
    if schema_lower:
        return schema_lower
    return sorted(input_schemas)[0] if input_schemas else ""


def _qualify_on_clause(
    on: str,
    raw_left: str,
    raw_right: str,
    qual_left: str,
    qual_right: str,
) -> str:
    """把 ON 子句里的裸表名替换为带 schema 前缀的表名（已带前缀的不改动）。"""
    result = on
    replacements = [
        (raw, qual)
        for raw, qual in ((raw_left, qual_left), (raw_right, qual_right))
        if raw and qual and raw != qual and "." not in raw
    ]
    replacements.sort(key=lambda item: len(item[0]), reverse=True)
    for raw, qual in replacements:
        pattern = re.compile(rf"(?<![A-Za-z0-9_.]){re.escape(raw)}(?=\.)", re.IGNORECASE)
        result = pattern.sub(qual, result)
    return result


def _qualify_graph(graph: JoinGraph, default_schema: str) -> JoinGraph:
    """把图谱中的裸表名映射到 `default_schema.<table_name>`，显式 `schema.table` 保持原样。"""
    prefix = (default_schema or "").strip().lower()
    if not prefix:
        return graph

    def qual(name: str) -> str:
        lowered = (name or "").strip().lower()
        if not lowered or "." in lowered:
            return lowered
        return f"{prefix}.{lowered}"

    qualified_relations: list[JoinRelation] = []
    for rel in graph.relations:
        q_left = qual(rel.left_table)
        q_right = qual(rel.right_table)
        q_on = _qualify_on_clause(rel.on, rel.left_table, rel.right_table, q_left, q_right)
        qualified_relations.append(
            JoinRelation(
                left_table=q_left,
                right_table=q_right,
                on=q_on,
                cardinality=rel.cardinality,
                note=rel.note,
                support=rel.support,
                verified=rel.verified,
                keys=list(rel.keys),
                source=rel.source,
            )
        )
    qualified_multi = {qual(table): note for table, note in graph.multi_row_tables.items()}
    qualified_bridges = {qual(table) for table in graph.bridge_tables}
    return JoinGraph(
        ds_schema=graph.ds_schema,
        relations=qualified_relations,
        multi_row_tables=qualified_multi,
        bridge_tables=qualified_bridges,
        ds_schemas=set(graph.ds_schemas),
    )


def build_for_tables(
    table_columns: Mapping[str, Iterable[str]] | Iterable[str] | None,
    ds_id: int | None = None,
    *,
    db_schema: str | None = None,
    max_relations: int = MAX_RELATIONS,
    max_bridge_tables: int = MAX_BRIDGE_TABLES,
    graph_path: Path | str | None = None,
) -> tuple[dict[str, set[str]] | None, str, list[dict]]:
    """按本次注入的表集合抽取 JOIN 子图 + 1 跳桥接补全，并渲染 Markdown。

    参数：
        table_columns: `{表名: set(字段名)}`，也接受 list/set 表名；`None` → 直接返回 `(None, "", [])`。
        ds_id: 知识库 id；不传 `db_schema` 时用它查 `schema_context.get_db_schema(ds_id)`。
        db_schema: 可直接指定 db_schema（测试/离线用，不依赖 DB）。
        max_relations: 最多展示的边数（默认 20）。
        max_bridge_tables: 1 跳桥接最多补几张中间表（默认 5）。
        graph_path: 自定义图谱文件路径（测试用；默认 `seed/epmp/join-graph.json`）。

    返回：
        `(new_table_columns, markdown_text, relations)`
        - `new_table_columns`: 新 dict（不修改入参）；含桥接表 + 各展示关系的关联键字段；
          无图谱/无命中时返回入参归一化后的副本 + `""` + `[]`。
        - `markdown_text`: 空串表示无图谱/无命中/单表；否则可直接拼到 `schema_text` 末尾。
        - `relations`: 展示的关系 dict 列表（含 `bridge` 标记）。

    说明：
        - 只加不减：不会移除 S 中已有的表/字段；
        - 单表（|S| < 2）不注入（无 JOIN 可言，也不输出防翻倍提示）；
        - 桥接表 M 必须出现在图谱关系里（构建期已保证其为核心池表）；不查 DB。
    """
    if table_columns is None:
        return None, "", []
    normalized = _normalize_table_columns(table_columns)
    if not normalized:
        return normalized, "", []

    schema = (db_schema or _resolve_db_schema(ds_id) or "").strip()
    if not schema:
        return normalized, "", []
    # 把当前库核心表集合传给 get_graph，兼容生产真实库名；ds1/demo_marketing 仍零副作用
    table_names = list(normalized.keys()) + _resolve_core_tables(ds_id)
    graph = get_graph(schema, path=graph_path, table_names=table_names)
    if graph is None or not graph.relations:
        return normalized, "", []

    tables_lower = {name.lower() for name in normalized}
    if len(tables_lower) < 2:
        return normalized, "", []

    # 多 Schema 适配：输入表名带 `schema.` 前缀时，把图谱里的裸表名映射到默认 schema，
    # 同时保留图谱里已显式声明 `schema.table` 的跨库边。
    if is_multi_schema(normalized.keys()):
        qual_prefix = _detect_qual_prefix(normalized.keys(), schema)
        if qual_prefix:
            graph = _qualify_graph(graph, qual_prefix)

    selected_all, _bridge_tables = _select_relations(
        graph,
        tables_lower,
        max_relations=max_relations,
        max_bridge_tables=max_bridge_tables,
    )
    if not selected_all:
        return normalized, "", []

    output = {name: set(columns) for name, columns in normalized.items()}
    output_lower = {name.lower(): name for name in output}

    selected_relations: list[dict] = []
    for relation, is_bridge in selected_all:
        # 桥接表不在 S 时补进 output；S 里已有则沿用原表名大小写
        for table_lower in (relation.left_table, relation.right_table):
            if table_lower not in output_lower:
                output[table_lower] = set()
                output_lower[table_lower] = table_lower
        left_name = output_lower[relation.left_table]
        right_name = output_lower[relation.right_table]
        for left_col, right_col in relation.keys:
            if left_col:
                output[left_name].add(left_col)
            if right_col:
                output[right_name].add(right_col)
        selected_relations.append(relation.to_prompt_dict(bridge=is_bridge))

    # 多行表防翻倍提示：S（含桥接补入表）中命中 multiRowTables 的表
    multi_notes: list[tuple[str, str]] = []
    final_lower = {name.lower() for name in output}
    for table_lower, note in graph.multi_row_tables.items():
        if table_lower in final_lower and note:
            multi_notes.append((output_lower.get(table_lower, table_lower), note))
    multi_notes = multi_notes[:MAX_MULTI_ROW_NOTES]

    markdown = _render_markdown(selected_all, multi_notes)
    bridge_count = sum(1 for _relation, is_bridge in selected_all if is_bridge)
    logger.info(
        "JOIN 图谱注入：schema=%s，输入 %s 表 → 输出 %s 表，边 %s 条（桥接 %s 条），防翻倍提示 %s 条，约 %s 字符",
        schema,
        len(tables_lower),
        len(output),
        len(selected_relations),
        bridge_count,
        len(multi_notes),
        len(markdown),
    )
    return output, markdown, selected_relations
