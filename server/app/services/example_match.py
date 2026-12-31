"""案例列匹配（M29-A）：请求列 → 命中案例 → 引用列闭包。

设计：
- 案例都是业务验证过的，匹配时**不按 verified 过滤**；`SELECT *` 案例跳过（另一个任务拦截保存）
- 匹配全部在内存里做（案例只有几十条），按 (ds_id, 案例数, max(updated_at)) 缓存解析结果
- 解析失败/无命中返回空，让调用方回退旧逻辑，不抛异常影响生成
"""

import logging
import re
import threading
from dataclasses import dataclass, field
from functools import lru_cache

import sqlglot
from sqlalchemy import func, select
from sqlglot import exp

from app.core.db import PlatformSession
from app.models import Glossary, SqlExample
from app.services.schema_context import POOL_CORE, schema_context
from app.services.schema_utils import resolve_table_name
from app.services.text_utils import bigrams, keyword_overlap

logger = logging.getLogger(__name__)

# 列清单标签：包括列：/包括：/需要的列：/输出列：/显示列：/列：
_COLUMN_LIST_LABEL = re.compile(
    r"(?:包括列|需要的列|需要列|输出列|显示列|包括|列)\s*[为是]?\s*[:：]\s*"
)
# 列清单后面常见的下一段标签，用来截断
_SECTION_LABEL = re.compile(
    r"(时间范围|筛选条件|过滤条件|其他条件|排序方式|排序|说明|要求)\s*[:：]"
)
# 列清单末尾的自然语言查询指令（含前导分隔符），用来截断避免被误当成输出列
_TRAILING_INSTRUCTION = re.compile(
    r"[ \t,，、;；]*("
    r"SQL\s*请|请加\s*LIMIT|加\s*LIMIT|"
    r"只返回|仅返回|最多返回|限制[^，,。；;\n]*?条|前\s*\d+\s*条|"
    r"按[^，,。；;\n]*?(?:排序|降序|升序)"
    r")",
    re.IGNORECASE,
)
# 列清单分隔符
_COLUMN_SPLIT = re.compile(r"[、,，;；\t]+")

# 2-gram 相似度阈值
_GRAM_JACCARD = 0.5

# 常见泛型后缀：两边都带同一后缀时，必须先比较剥离后缀后的核心词根
_GENERIC_SUFFIXES = (
    "编号", "编码", "名称", "名字", "状态", "类型", "分类", "日期", "时间",
    "金额", "电量", "方式", "标志", "用途", "性质", "容量", "地址", "版本",
)

# O5：内置电力营销高频列名等价组（与 t_glossary 同义词合并生效）
_BUILTIN_COLUMN_SYNONYMS: list[set[str]] = [
    {"户号", "用户编号", "客户编号", "电网户号", "用电户号"},
    {"户名", "用户名称", "客户名称", "企业名称"},
    {"供电单位", "单位名称", "管理单位", "供电所", "供电所名称"},
    {"单位编码", "单位编号", "组织编号", "供电单位编码"},
    {"电价码", "电价编码", "执行电价编号", "电价编号"},
    {"电价名称", "执行电价名称", "目录电价名称"},
    {"用电地址", "地址", "客户地址", "用户地址"},
    {"联系方式", "联系电话", "手机号", "电话"},
    {"欠费", "欠费金额", "欠费值", "电费欠费"},
]

# O5：列名泛型后缀常见拆法（"用户" 等单字词根不参与后缀剥离后的包含匹配）
def _strip_generic_suffix(text: str) -> tuple[str, str]:
    """返回 (核心词根, 命中的后缀)；没有命中返回 (原串, "")。"""
    for suffix in _GENERIC_SUFFIXES:
        if text.endswith(suffix) and len(text) > len(suffix):
            return text[: -len(suffix)], suffix
    return text, ""


def _core_match(core_a: str, core_b: str) -> bool:
    if not core_a or not core_b:
        return False
    if core_a == core_b:
        return True
    shorter, longer = sorted((core_a, core_b), key=len)
    # 防止 2 字泛化名词跨业务域包含误配（如「终端」误配「缴费终端」、「用户」误配「发电用户」）
    if len(shorter) >= 3 and len(shorter) / len(longer) >= 0.6 and shorter in longer:
        return True
    grams_a, grams_b = bigrams(core_a), bigrams(core_b)
    union = grams_a | grams_b
    return bool(union) and len(grams_a & grams_b) / len(union) >= _GRAM_JACCARD


_cache_lock = threading.Lock()
# key: (ds_id, 启用案例数, max(updated_at)) -> 解析后的案例
_example_cache: dict[tuple[int, int, str], list["ParsedExample"]] = {}


@dataclass
class ParsedExample:
    """缓存里的一条案例解析结果。"""

    id: int
    question: str
    sql_text: str
    domain: str | None
    output_columns: list[str]
    referenced: dict[str, set[str]] = field(default_factory=dict)
    output_norms: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.output_norms and self.output_columns:
            self.output_norms = [_norm(item) for item in self.output_columns]


@dataclass
class MatchedExample:
    """命中案例。"""

    id: int
    question: str
    sql_text: str
    score: float
    covered: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    domain: str | None = None
    referenced: dict[str, set[str]] = field(default_factory=dict)


@dataclass
class MatchResult:
    """一次列匹配的结果。"""

    matched: list[MatchedExample] = field(default_factory=list)
    missing_columns: list[str] = field(default_factory=list)
    requested_columns: list[str] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(self.matched)


# ---------- 文本/列名归一化 ----------
@lru_cache(maxsize=8192)
def _norm(text: str | None) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"[\s`'\"“”‘’（）()【】\[\]，,。.:：、;；/\\|]+", "", text)
    return cleaned.lower()


def _basic_match_norm(a: str, b: str) -> bool:
    """对已归一化字符串的精确 → 泛型后缀词根 → 包含 → 2-gram 匹配。"""
    if not a or not b:
        return False
    if a == b:
        return True
    core_a, suffix_a = _strip_generic_suffix(a)
    core_b, suffix_b = _strip_generic_suffix(b)
    if suffix_a and suffix_a == suffix_b:
        # 两边同一泛型后缀：只允许核心词根匹配/高重叠，避免仅靠公共后缀命中
        return _core_match(core_a, core_b)
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    if shorter in longer:
        # 较短串≥4 且长度比≥0.5 的包含才算匹配；
        # 禁止 ≤3 字的裸实体名（如「计量点」「电费」）通过 2-gram Jaccard 绕过此阈值误领「计量点用途/状态」等属性列
        return len(shorter) >= 4 and len(shorter) / len(longer) >= 0.5
    grams_a, grams_b = bigrams(a), bigrams(b)
    union = grams_a | grams_b
    if len(union) >= 2:
        return len(grams_a & grams_b) / len(union) >= _GRAM_JACCARD
    return False


def _basic_match(left: str, right: str) -> bool:
    """精确 → 泛型后缀词根 → 包含（较短串≥4 且长度比≥0.5） → 2-gram Jaccard≥0.5。

    O5 防误配：
    - 两边都以同一泛型后缀结尾（编号/名称/类型...）时，先剥离后缀比较核心词根，
      避免「计量点编号 ↔ 抄表段编号」「台区名称 ↔ 线路名称」误命中；
    - 包含匹配要求较短串 ≥4 字且长度比 ≥0.5，避免「电费」这种 2 字短词包含长列名假命中。
    """
    return _basic_match_norm(_norm(left), _norm(right))


# ---------- 用户请求列 ----------
def parse_requested_columns(question: str) -> list[str]:
    """解析问题里的列清单（标准格式），支持多行/顿号/中英文逗号/冒号。"""
    if not question:
        return []
    match = _COLUMN_LIST_LABEL.search(question)
    if match is None:
        return []
    remaining = question[match.end() :]
    lines: list[str] = []
    for raw_line in remaining.splitlines():
        line = raw_line.strip().lstrip("-*· ").strip()
        if not line:
            if lines:
                break
            continue
        instruction = _TRAILING_INSTRUCTION.search(line)
        if instruction is not None:
            line = line[: instruction.start()].strip()
            if not line:
                break
        section = _SECTION_LABEL.search(line)
        if section is not None:
            line = line[: section.start()].strip()
            if not line:
                break
        if "。" in line:
            line = line.split("。", 1)[0].strip()
        if line:
            lines.append(line)

    columns: list[str] = []
    seen: set[str] = set()
    for line in lines:
        for item in _COLUMN_SPLIT.split(line):
            value = item.strip().strip("`'\"“”‘’").strip()
            # 去掉「为：户号 / 是：户号」里多余的引导字，但保留「是否xxx」开头的「是」
            value = re.sub(r"^(?:为|是(?!否))", "", value).strip()
            if not value or len(value) > 64:
                continue
            key = _norm(value)
            if not key or key in seen:
                continue
            seen.add(key)
            columns.append(value)
    return columns


# ---------- SQL 输出列 ----------
def _projection_name(projection: exp.Expression) -> str:
    alias = projection.alias
    if alias:
        return str(alias)
    if isinstance(projection, exp.Column):
        return projection.name
    name = projection.alias_or_name
    if name:
        return str(name)
    return projection.sql(dialect="mysql")


def _has_star_projection(select_expr: exp.Select) -> bool:
    """O5：识别 SELECT * 与 t.*（sqlglot 中 t.* 的 projection.name 为空串）。"""
    for projection in select_expr.expressions:
        if isinstance(projection, exp.Star):
            return True
        if isinstance(projection, exp.Column) and isinstance(projection.this, exp.Star):
            return True
    return False


def extract_select_columns(sql: str) -> list[dict]:
    """解析 SELECT 输出列：别名优先，其次裸列名；附带底层引用的表/字段。"""
    try:
        tree = sqlglot.parse_one(sql or "", dialect="mysql")
        select_expr = tree.find(exp.Select)
        if select_expr is None:
            return []
        if _has_star_projection(select_expr):
            return []
        results: list[dict] = []
        for projection in select_expr.expressions:
            source_columns = [
                {"table": column.table or "", "name": column.name}
                for column in projection.find_all(exp.Column)
            ]
            results.append(
                {
                    "name": _projection_name(projection),
                    "expression": projection.sql(dialect="mysql"),
                    "sourceColumns": source_columns,
                }
            )
        return results
    except Exception:  # noqa: BLE001 - 解析失败让调用方回退
        logger.debug("解析案例 SELECT 失败：%s", (sql or "")[:100], exc_info=True)
        return []


# ---------- 引用列闭包 ----------
def _table_columns(snapshot) -> dict[str, object]:
    if snapshot is None:
        return {}
    return {table.table_name.lower(): table for table in snapshot.tables}


def extract_referenced_columns(sql: str, ds_id: int | None = None) -> dict[str, set[str]]:
    """案例 SQL 的引用列闭包：SELECT + JOIN ON/USING + WHERE/HAVING + GROUP/ORDER。

    返回 {表名: {字段名}}，每张表补 `id`（若字典存在）；解析失败/SELECT * 返回 {}。
    """
    snapshot = schema_context.get_snapshot(ds_id)
    lookup = _table_columns(snapshot)
    if not lookup:
        return {}
    try:
        tree = sqlglot.parse_one(sql or "", dialect="mysql")
    except Exception:  # noqa: BLE001
        return {}
    select_expr = tree.find(exp.Select)
    if select_expr is None:
        return {}
    if _has_star_projection(select_expr):
        return {}

    lookup_names = {key: key for key in lookup}
    default_schema = getattr(snapshot, "default_schema", "") or getattr(snapshot, "db_schema", "") or ""
    cte_names = {
        cte.alias.lower()
        for cte in tree.find_all(exp.CTE)
        if getattr(cte, "alias", None)
    }

    def resolve_ast_table(table: exp.Table) -> str | None:
        name = (table.name or "").strip()
        if not name:
            return None
        if not table.db and name.lower() in cte_names:
            return None
        db_part = (table.db or "").strip()
        raw = f"{db_part}.{name}" if db_part else name
        key = resolve_table_name(raw, lookup_names, default_schema)
        return lookup[key].table_name if key else None

    alias_to_table: dict[str, str] = {}
    derived_aliases: set[str] = set(cte_names)
    for subquery in tree.find_all(exp.Subquery):
        alias = (subquery.alias or "").lower()
        if alias:
            derived_aliases.add(alias)
    for table in tree.find_all(exp.Table):
        actual = resolve_ast_table(table)
        if not actual:
            continue
        name = (table.name or "").strip()
        db_part = (table.db or "").strip()
        full_lower = f"{db_part}.{name}".lower() if db_part else name.lower()
        alias_to_table[full_lower] = actual
        alias_to_table[actual.lower()] = actual
        if table.alias:
            alias_to_table[table.alias.lower()] = actual
        else:
            alias_to_table[name.lower()] = actual

    owners: dict[str, list[str]] = {}
    for table in lookup.values():
        for column in table.columns:
            owners.setdefault(column.column_name.lower(), []).append(table.table_name)

    # 整条 SQL AST 中真实出现的表（只包含当前知识库字典里存在的表）
    sql_tables: set[str] = set()
    for table in tree.find_all(exp.Table):
        actual = resolve_ast_table(table)
        if actual:
            sql_tables.add(actual)

    scope_binding_cache: dict[int, tuple[dict[str, str], set[str], list[str]]] = {}

    def scope_bindings(select_node: exp.Select) -> tuple[dict[str, str], set[str], list[str]]:
        """当前 SELECT 直接 FROM/JOIN 的别名映射、派生表别名与真实表列表（不含嵌套子查询内部）。"""
        cache_key = id(select_node)
        cached = scope_binding_cache.get(cache_key)
        if cached is not None:
            return cached
        sources: list[exp.Expression] = []
        from_expr = select_node.args.get("from_") or select_node.args.get("from")
        if from_expr is not None:
            sources.append(from_expr)
        for join in select_node.args.get("joins") or []:
            sources.append(join)

        s_aliases: dict[str, str] = {}
        s_derived: set[str] = set(cte_names)
        s_tables: list[str] = []
        for source in sources:
            for subquery in source.find_all(exp.Subquery):
                if subquery.find_ancestor(exp.Select) is not select_node:
                    continue
                if subquery.alias:
                    s_derived.add(subquery.alias.lower())
            for table in source.find_all(exp.Table):
                if table.find_ancestor(exp.Select) is not select_node:
                    continue
                name = (table.name or "").strip()
                if not name:
                    continue
                if not table.db and name.lower() in cte_names:
                    s_derived.add((table.alias_or_name or name).lower())
                    s_derived.add(name.lower())
                    continue
                actual = resolve_ast_table(table)
                if not actual:
                    continue
                s_tables.append(actual)
                db_part = (table.db or "").strip()
                full_lower = f"{db_part}.{name}".lower() if db_part else name.lower()
                s_aliases[full_lower] = actual
                s_aliases[actual.lower()] = actual
                if table.alias:
                    s_aliases[table.alias.lower()] = actual
                else:
                    s_aliases[name.lower()] = actual

        result_tuple = (s_aliases, s_derived, s_tables)
        scope_binding_cache[cache_key] = result_tuple
        return result_tuple

    def scope_tables(select_node: exp.Select) -> list[str]:
        """当前 SELECT 直接 FROM/JOIN 的表（不含子查询里的表）。"""
        return scope_bindings(select_node)[2]

    def scope_derived_outputs(select_node: exp.Select) -> set[str]:
        """当前 SELECT 直接引用的子查询(Derived Table)的输出列名（归一化）。"""
        nodes: list[exp.Subquery] = []
        from_expr = select_node.args.get("from_") or select_node.args.get("from")
        if from_expr is not None:
            nodes.extend(from_expr.find_all(exp.Subquery))
        for join in select_node.args.get("joins") or []:
            nodes.extend(join.find_all(exp.Subquery))
        outputs: set[str] = set()
        for subquery in nodes:
            if subquery.find_ancestor(exp.Select) is not select_node:
                continue
            sub = subquery.find(exp.Select)
            if sub is None:
                continue
            for projection in sub.expressions:
                outputs.add(_norm(_projection_name(projection)))
        return outputs

    referenced: dict[str, set[str]] = {}

    def add(table_name: str, column_name: str) -> None:
        table = lookup.get(table_name.lower())
        if table is None:
            return
        actual = next(
            (c.column_name for c in table.columns if c.column_name.lower() == column_name.lower()),
            None,
        )
        if actual is None:
            return
        referenced.setdefault(table.table_name, set()).add(actual)

    for column in tree.find_all(exp.Column):
        col_table = (column.table or "").strip()
        col_db = (column.db or "").strip()
        qualifier = f"{col_db}.{col_table}" if col_db and col_table else col_table
        column_name = column.name
        if not column_name:
            continue
        if qualifier:
            q_lower = qualifier.lower()
            table_name: str | None = None
            is_derived = False
            scope = column.find_ancestor(exp.Select)
            while scope is not None:
                s_aliases, s_derived, _ = scope_bindings(scope)
                if q_lower in s_aliases:
                    table_name = s_aliases[q_lower]
                    break
                if q_lower in s_derived:
                    is_derived = True
                    break
                scope = scope.find_ancestor(exp.Select)
            if is_derived:
                # 引用派生表别名（如子查询 x.qf_amt），底层字段由其内部查询负责
                continue
            if table_name is None:
                if q_lower in derived_aliases:
                    continue
                table_name = alias_to_table.get(q_lower)
                if table_name is None:
                    resolved_key = resolve_table_name(qualifier, lookup_names, default_schema)
                    if resolved_key:
                        table_name = lookup[resolved_key].table_name
            if table_name:
                add(table_name, column_name)
        else:
            # 未写表前缀：先按所在 SELECT 的 FROM/JOIN 判断归属（避免 `id` 这种
            # 常见字段被字典里几百张表都认领）；若命中的是子查询输出别名则跳过；
            # 再退回下一层 SELECT，最后才用全局字段字典候选
            found = False
            scope = column.find_ancestor(exp.Select)
            while scope is not None and not found:
                candidates = [
                    table_name
                    for table_name in scope_tables(scope)
                    if column_name.lower()
                    in {
                        item.column_name.lower()
                        for item in lookup[table_name.lower()].columns
                    }
                ]
                if candidates:
                    for table_name in candidates:
                        add(table_name, column_name)
                    found = True
                    break
                if _norm(column_name) in scope_derived_outputs(scope):
                    found = True
                    break
                scope = scope.find_ancestor(exp.Select)
            if not found:
                for table_name in owners.get(column_name.lower(), []):
                    # 只允许把 SQL 里真实出现过的表拉进闭包，禁止全局表膨胀
                    if table_name in sql_tables:
                        add(table_name, column_name)

    for table_name in list(referenced):
        add(table_name, "id")
    return referenced


# ---------- 案例/口径加载与缓存 ----------
def _cache_key(ds_id: int) -> tuple[int, int, str]:
    with PlatformSession() as db:
        count, max_updated = db.execute(
            select(func.count(SqlExample.id), func.max(SqlExample.updated_at)).where(
                SqlExample.ds_id == ds_id, SqlExample.enabled == 1
            )
        ).one()
    return int(ds_id), int(count or 0), str(max_updated or "")


def _parse_example(row: SqlExample, ds_id: int) -> ParsedExample | None:
    outputs = extract_select_columns(row.sql_text)
    if not outputs:
        return None
    return ParsedExample(
        id=row.id,
        question=row.question,
        sql_text=row.sql_text,
        domain=row.domain,
        output_columns=[item["name"] for item in outputs if item.get("name")],
        referenced=extract_referenced_columns(row.sql_text, ds_id),
    )


def _load_parsed_examples(ds_id: int) -> list[ParsedExample]:
    """按 (ds_id, count, max_updated_at) 缓存解析后的案例。"""
    try:
        key = _cache_key(ds_id)
    except Exception:  # noqa: BLE001 - 读库失败回退
        logger.warning("读取案例缓存 key 失败", exc_info=True)
        return []
    with _cache_lock:
        cached = _example_cache.get(key)
    if cached is not None:
        return cached

    try:
        with PlatformSession() as db:
            rows = db.scalars(
                select(SqlExample)
                .where(SqlExample.ds_id == ds_id, SqlExample.enabled == 1)
                .order_by(SqlExample.id)
            ).all()
            parsed = [item for item in (_parse_example(row, ds_id) for row in rows) if item]
    except Exception:  # noqa: BLE001
        logger.warning("解析案例库失败，本次不做列匹配", exc_info=True)
        return []

    with _cache_lock:
        for old_key in [item for item in _example_cache if item[0] == ds_id and item != key]:
            _example_cache.pop(old_key, None)
        _example_cache[key] = parsed
    return parsed


def refresh(ds_id: int | None = None) -> None:
    """清空缓存（案例增删改后可选调用；key 本身也会自动变化）。"""
    with _cache_lock:
        if ds_id is None:
            _example_cache.clear()
        else:
            for key in [item for item in _example_cache if item[0] == ds_id]:
                _example_cache.pop(key, None)


def _load_glossary_groups(ds_id: int) -> list[set[str]]:
    """口径同义词组：{term, synonyms...}，用于列匹配。"""
    try:
        with PlatformSession() as db:
            rows = db.scalars(
                select(Glossary).where(
                    Glossary.enabled == 1, Glossary.ds_id.in_((0, ds_id))
                )
            ).all()
    except Exception:  # noqa: BLE001
        return []
    groups: list[set[str]] = []
    for row in rows:
        members = {_norm(row.term)}
        for synonym in (row.synonyms or "").replace("，", ",").split(","):
            members.add(_norm(synonym.strip()))
        members = {item for item in members if item}
        if len(members) >= 1:
            groups.append(members)
    return groups


def _column_matches(requested: str, output: str, glossary_groups: list[set[str]]) -> bool:
    req_n, out_n = _norm(requested), _norm(output)
    if _basic_match_norm(req_n, out_n):
        return True
    for group in glossary_groups:
        if any(_basic_match_norm(req_n, _norm(member)) for member in group) and any(
            _basic_match_norm(out_n, _norm(member)) for member in group
        ):
            return True
    return False


# ---------- 主入口 ----------
def match_examples(
    question: str,
    requested_columns: list[str],
    ds_id: int | None = None,
    top_n: int = 3,
) -> MatchResult:
    """按请求列匹配案例，返回命中案例与缺列（无命中时 matched 为空）。"""
    if ds_id is None:
        ds_id = schema_context.default_ds_id()
    if ds_id is None or not requested_columns:
        return MatchResult(requested_columns=list(requested_columns or []))

    parsed = _load_parsed_examples(ds_id)
    if not parsed:
        return MatchResult(requested_columns=list(requested_columns))
    glossary_groups = list(_BUILTIN_COLUMN_SYNONYMS) + _load_glossary_groups(ds_id)

    # 预归一化同义词组并按请求列建索引（与 _column_matches 100% 等价，避免百万级重复匹配）
    norm_groups: list[tuple[str, ...]] = []
    for group in glossary_groups:
        members = tuple(sorted({m for m in (_norm(item) for item in group) if m}))
        if members:
            norm_groups.append(members)

    req_items: list[tuple[str, str]] = [(requested, _norm(requested)) for requested in requested_columns]
    req_group_hits: dict[str, tuple[int, ...]] = {}
    for _, req_n in req_items:
        if req_n and req_n not in req_group_hits:
            req_group_hits[req_n] = tuple(
                idx
                for idx, members in enumerate(norm_groups)
                if any(_basic_match_norm(req_n, member) for member in members)
            )

    out_group_cache: dict[tuple[str, int], bool] = {}
    pair_cache: dict[tuple[str, str], bool] = {}

    def _pair_matches(req_n: str, out_n: str) -> bool:
        if not req_n or not out_n:
            return False
        key = (req_n, out_n)
        cached = pair_cache.get(key)
        if cached is not None:
            return cached
        if _basic_match_norm(req_n, out_n):
            pair_cache[key] = True
            return True
        matched_group = False
        for idx in req_group_hits.get(req_n, ()):
            gkey = (out_n, idx)
            g_hit = out_group_cache.get(gkey)
            if g_hit is None:
                g_hit = any(_basic_match_norm(out_n, member) for member in norm_groups[idx])
                out_group_cache[gkey] = g_hit
            if g_hit:
                matched_group = True
                break
        pair_cache[key] = matched_group
        return matched_group

    # 预计算每条启用案例的列覆盖集合与问题相似度
    candidates: list[dict] = []
    for example in parsed:
        out_norms = example.output_norms or [_norm(col) for col in example.output_columns]
        covered: list[str] = []
        missing: list[str] = []
        for requested, req_n in req_items:
            if any(_pair_matches(req_n, out_n) for out_n in out_norms):
                covered.append(requested)
            else:
                missing.append(requested)
        if not covered:
            continue
        candidates.append(
            {
                "example": example,
                "covered": covered,
                "covered_set": set(covered),
                "missing": missing,
                "q_sim": keyword_overlap(question, example.question),
            }
        )

    # O5：贪心集合覆盖（Set Cover）
    # - 最多取 max(top_n, 4) 条用于闭包合并
    # - 每轮选新增覆盖 gain 最大的案例；无 gain 时仅在 selected<top_n 时按覆盖数/q_sim 补齐
    remaining = set(requested_columns)
    selected: list[dict] = []
    selected_ids: set[int] = set()
    max_closure_examples = max(top_n, 4)
    while len(selected) < max_closure_examples:
        available = [item for item in candidates if item["example"].id not in selected_ids]
        if not available:
            break
        gains = [(len(item["covered_set"] & remaining), item) for item in available]
        best_gain = max((gain for gain, _ in gains), default=0)
        if best_gain > 0:
            best = max(
                gains,
                key=lambda pair: (
                    pair[0],
                    len(pair[1]["covered_set"]),
                    pair[1]["q_sim"],
                    -pair[1]["example"].id,
                ),
            )[1]
            selected.append(best)
            selected_ids.add(best["example"].id)
            remaining -= best["covered_set"]
            continue
        # 无新增覆盖：只是补足条数（最多到 top_n），且要求问题相似度 >=1
        if len(selected) < top_n:
            fillable = [
                item
                for item in available
                if item["covered_set"] and item["q_sim"] >= 1
            ]
            if not fillable:
                break
            best = max(
                fillable,
                key=lambda item: (
                    len(item["covered_set"]),
                    item["q_sim"],
                    -item["example"].id,
                ),
            )
            selected.append(best)
            selected_ids.add(best["example"].id)
            continue
        break

    snapshot = None
    if schema_context._loaded or "get_snapshot" in schema_context.__dict__:
        try:
            snapshot = schema_context.get_snapshot(ds_id)
        except Exception:  # noqa: BLE001
            snapshot = None

    def _normalize_referenced(raw_ref: dict[str, set[str]]) -> dict[str, set[str]]:
        if not raw_ref or snapshot is None or not snapshot.is_multi_schema:
            return raw_ref
        known = {t.table_name.lower(): t.table_name for t in snapshot.tables}
        normalized_ref: dict[str, set[str]] = {}
        for tbl, cols in raw_ref.items():
            resolved = resolve_table_name(tbl, known, snapshot.default_schema) or tbl
            normalized_ref.setdefault(resolved, set()).update(cols)
        return normalized_ref

    matched = [
        MatchedExample(
            id=item["example"].id,
            question=item["example"].question,
            sql_text=item["example"].sql_text,
            domain=item["example"].domain,
            score=round(3.0 * len(item["covered"]) + item["q_sim"], 2),
            covered=item["covered"],
            missing=item["missing"],
            referenced=_normalize_referenced(item["example"].referenced),
        )
        for item in selected
    ]
    # O5：missing 只按最终选中的案例计算（不再用全部候选的 covered_any）
    selected_covered: set[str] = set()
    for item in selected:
        selected_covered.update(item["covered_set"])
    missing_columns = [item for item in requested_columns if item not in selected_covered]
    logger.info(
        "案例列匹配（贪心覆盖）：请求列 %s 个，命中案例 %s 个，缺列 %s",
        len(requested_columns),
        [(item.id, item.score) for item in matched],
        missing_columns,
    )
    return MatchResult(
        matched=matched,
        missing_columns=missing_columns,
        requested_columns=list(requested_columns),
    )
