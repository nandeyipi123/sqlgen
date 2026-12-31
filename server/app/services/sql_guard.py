"""SQL 硬校验：拦住"能生成但一定不对"的 SQL（docs/02 §4.3）。

五道检查：
1. 去注释后必须以 SELECT 开头（目标库 MySQL 5.7，禁止 WITH/CTE）
2. 只允许单条语句
3. 危险关键字黑名单（写操作 / 文件读写 / 拖库函数）
4. 表名必须在 schema 字典里
5. 字段名必须在白名单里（抓模型幻觉），失败信息用于回灌修复
附加：禁止 MySQL 5.7 不支持的 CTE（WITH）与窗口函数（OVER()）。

解析失败时降级为正则校验；正则也确定不了就放行并标记 verified=False，
最终由只读试跑兜底（标记 UNVERIFIED 的依据）。
"""

import logging
import re
from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from app.core.config import settings
from app.services.schema_context import schema_context
from app.services.schema_utils import is_multi_schema, resolve_table_name, split_table_name

logger = logging.getLogger(__name__)

# 危险关键字（不区分大小写，匹配前会去掉注释和字符串字面量）
DANGEROUS_KEYWORDS = (
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "TRUNCATE",
    "ALTER",
    "CREATE",
    "GRANT",
    "REVOKE",
    "LOAD_FILE",
    "OUTFILE",
    "DUMPFILE",
    "SLEEP",
    "BENCHMARK",
)

# 修复提示里最多列多少个可用字段/表，避免 error 文本过长
_MAX_HINT_COLUMNS = 12
_MAX_HINT_TABLES = 10


@dataclass
class GuardResult:
    """校验结果。"""

    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)
    parse_ok: bool = True
    # verified=False 表示"没能完成静态校验"，最终状态应标记为未验证
    verified: bool = False
    sql: str = ""
    # O9：NULL AS 占位列名（不拦截，仅告警）
    null_columns: list[str] = field(default_factory=list)


# ---------- 文本清洗 ----------
def strip_comments(sql: str) -> str:
    """去掉 /* */、--、# 三种注释。"""
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"#[^\n]*", " ", sql)
    return sql


def strip_strings(sql: str) -> str:
    """把字符串字面量的内容清空，避免把 'DELETE' 这类值当关键字。"""
    sql = re.sub(r"'(?:[^'\\]|\\.|'')*'", "''", sql)
    sql = re.sub(r'"(?:[^"\\]|\\.)*"', '""', sql)
    return sql


def _cleaned(sql: str) -> str:
    """去注释 + 去字符串内容，用于关键字/关键字检查。"""
    return strip_strings(strip_comments(sql))


# ---------- 组织编号提取（O9） ----------
_ORG_NUMBER = r"[0-9]{4,12}"
_ORG_NUMBER_SEP = r"(?:\s*(?:以及|或者|或|和|及|与|、|,|，|/|;|；)\s*|\s+)"
_ORG_NOS_PATTERN = re.compile(
    r"组织编号\s*[为是]?\s*[:：]?\s*"
    rf"({_ORG_NUMBER}(?:{_ORG_NUMBER_SEP}{_ORG_NUMBER})*)"
)


def extract_org_nos(question: str) -> list[str]:
    """提取问题中「组织编号」引导的连续数字编号（按出现顺序去重）。

    支持：
    - `组织编号为 5100120` / `组织编号：5100150`
    - `组织编号为 5100120 或 5100108`
    - `组织编号为 5100120、5100108和5100105`
    - `组织编号 5100120, 5100108`
    """
    if not question:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for match in _ORG_NOS_PATTERN.finditer(question):
        for number in re.findall(_ORG_NUMBER, match.group(1)):
            if number not in seen:
                seen.add(number)
                result.append(number)
    return result


# ---------- 提示信息 ----------
def _available_tables_hint(whitelist: dict[str, set[str]]) -> str:
    names = sorted(whitelist)[:_MAX_HINT_TABLES]
    return f"（可用表：{'、'.join(names)}）" if names else ""


def _available_columns_hint(table: str | None, whitelist: dict[str, set[str]]) -> str:
    if table:
        cols_set = whitelist.get(table)
        if cols_set is None:
            table_lower = table.lower()
            cols_set = next(
                (cols for name, cols in whitelist.items() if name.lower() == table_lower),
                set(),
            )
        columns = sorted(cols_set)[:_MAX_HINT_COLUMNS]
        return f"（{table} 的可用字段：{'、'.join(columns)}）" if columns else ""
    all_columns = sorted({column for columns in whitelist.values() for column in columns})[
        :_MAX_HINT_COLUMNS
    ]
    return f"（可用字段：{'、'.join(all_columns)}）" if all_columns else ""


# ---------- 主入口 ----------
def check(
    sql: str,
    whitelist: dict[str, set[str]] | None = None,
    question: str | None = None,
    requested_columns: list[str] | None = None,
    strict_standard: bool = False,
    ds_id: int | None = None,
) -> GuardResult:
    """校验一条 SQL。whitelist 不传时用当前 schema 快照。

    O9：strict_standard=True 且 settings.semantic_guard_enabled 时追加后置语义检查
    （漏请求列 / 漏组织编号过滤 / 反模式升级）；NULL AS 占位只告警不拦截。
    """
    sql = (sql or "").strip()
    if whitelist is None:
        whitelist = schema_context.get_whitelist(ds_id)
    if not sql:
        return GuardResult(ok=False, errors=["SQL 为空"], verified=False, sql=sql)
    question = question or ""
    org_nos = extract_org_nos(question)
    semantic_active = bool(settings.semantic_guard_enabled)
    strict_active = bool(semantic_active and strict_standard)

    cleaned = _cleaned(sql)

    # ① 必须以 SELECT 开头。目标库是 MySQL 5.7，不支持 CTE（WITH），所以这里也不允许 WITH
    if re.match(r"(?is)^\s*with\b", cleaned):
        return GuardResult(
            ok=False,
            errors=[
                "目标数据库 MySQL 5.7 不支持 CTE（WITH），请改用嵌套子查询或派生表 FROM (SELECT ...) t"
            ],
            verified=False,
            sql=sql,
        )
    if not re.match(r"(?is)^\s*select\b", cleaned):
        return GuardResult(
            ok=False,
            errors=["只允许 SELECT 查询（不能包含写操作或 DDL）"],
            verified=False,
            sql=sql,
        )

    # ③ 危险关键字（先查，命中就不必解析了）
    errors = [
        f"包含不允许的关键字：{keyword}"
        for keyword in DANGEROUS_KEYWORDS
        if re.search(r"\b" + keyword + r"\b", cleaned.upper())
    ]
    if errors:
        return GuardResult(ok=False, errors=errors, verified=False, sql=sql)

    # ② 单语句 + ④⑤ 表/字段白名单（需要 AST）
    try:
        expressions = [item for item in sqlglot.parse(sql, dialect="mysql") if item is not None]
    except ParseError as exc:
        logger.warning("sqlglot 解析失败，走降级正则校验：%s", exc)
        return _degraded_check(sql, whitelist)

    if len(expressions) != 1:
        return GuardResult(
            ok=False,
            errors=[f"只允许单条 SQL 语句（检测到 {len(expressions)} 条）"],
            verified=False,
            sql=sql,
        )

    expression = expressions[0]
    if not isinstance(expression, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        return GuardResult(ok=False, errors=["只允许 SELECT 查询"], verified=False, sql=sql)

    # ⑥ MySQL 5.7 语法能力：禁止 CTE / 窗口函数（生产库实测 5.7.27 不支持）
    unsupported: list[str] = []
    if expression.find(exp.CTE) is not None:
        unsupported.append(
            "目标数据库 MySQL 5.7 不支持 CTE（WITH），请改用嵌套子查询或派生表 FROM (SELECT ...) t"
        )
    if any(True for _ in expression.find_all(exp.Window)):
        unsupported.append(
            "目标数据库 MySQL 5.7 不支持窗口函数（OVER()），请改用子查询/自连接实现排名或分组比较"
        )
    if unsupported:
        logger.warning("SQL 使用了 MySQL 5.7 不支持的语法：%s", unsupported)
        return GuardResult(
            ok=False,
            errors=unsupported,
            tables=_real_tables(expression),
            verified=False,
            sql=sql,
        )

    warnings: list[str] = []
    tables = _real_tables(expression)

    # ⑥ 组织过滤反模式（M9 warning，不阻断）：用单位/客户名称模糊匹配代替 org_no 映射
    # 注意：这里用原始 sql 而不是 cleaned——cleaned 会把字符串字面量（'%永安%'）清掉
    org_name_like = re.search(r"(?is)\bac_org\s*\.\s*`?name`?\s+like\s+'%", sql)
    cons_name_like = re.search(r"(?is)\bcons_name\s+like\s+'%", sql)
    org_name_col_like = re.search(r"(?is)\borg_name\s+like\s+'%", sql)
    if org_name_like or org_name_col_like:
        message = (
            "检测到用单位名称 LIKE '%xx%' 过滤：应先按【组织单位】把单位名映射为 org_no 再过滤（规则 14），"
            "不要用 ac_org.name LIKE 或 org_name LIKE 代替"
        )
        if strict_active and org_nos:
            errors.append(message)
        else:
            warnings.append(message)
    if cons_name_like:
        # 按户名关键词筛选是合法用法，最多作为提醒，绝不升级为 errors
        warnings.append(
            "检测到按客户名称 LIKE '%xx%' 过滤：如为按户名关键词筛选属合法用法；"
            "若用于替代组织过滤，请先按【组织单位】把单位名映射为 org_no 再过滤（规则 14）"
        )

    # ⑦ CASE WHEN 硬编码字典（M10 warning，不阻断）：
    #    形如 CASE org_no WHEN '5100102' THEN '三台永安电力' ... END，分支 ≥5 且是"数字码→中文名"。
    #    只对"编码/id 列"提示；像 elec_type_code 这种枚举中文化是规则 11 要求的，不能误报。
    for case in expression.find_all(exp.Case):
        branches = case.args.get("ifs") or []
        if len(branches) < 5:
            continue
        subject = case.args.get("this")
        subject_name = (subject.name or "").lower() if isinstance(subject, exp.Column) else ""
        looks_like_code = subject_name.endswith(("_no", "_id")) or subject_name in {
            "id", "org_no", "org_id", "company_no", "unit_no", "org",
        }
        if not looks_like_code:
            continue
        numeric = 0
        chinese = 0
        for branch in branches:
            condition = branch.args.get("this")
            result = branch.args.get("true")
            if (
                isinstance(condition, exp.Literal)
                and condition.is_string
                and str(condition.this).strip().isdigit()
            ):
                numeric += 1
            if (
                isinstance(result, exp.Literal)
                and result.is_string
                and re.search(r"[\u4e00-\u9fff]", str(result.this))
            ):
                chinese += 1
        if numeric >= 5 and chinese >= 5:
            message = (
                f"疑似 CASE WHEN 硬编码字典（{len(branches)} 个分支，如 org_no→单位名）："
                "应 JOIN ac_org / m_p_code 等字典表取名称，不要把字典值写死在 SQL 里（规则 14）"
            )
            if strict_active and org_nos:
                errors.append(message)
            else:
                warnings.append(message)
            break

    # ⑧ O9 后置语义守卫（settings.semantic_guard_enabled 时生效）
    null_columns: list[str] = []
    if semantic_active:
        outer_select = _outer_select(expression)
        if outer_select is not None:
            # D · NULL AS 占位检测（不拦截，仅告警）
            for projection in outer_select.expressions:
                if isinstance(projection, exp.Alias) and isinstance(projection.this, exp.Null):
                    alias = str(projection.alias or "").strip()
                    if alias and alias not in null_columns:
                        null_columns.append(alias)
            if null_columns:
                warnings.append(
                    "以下列未找到对应字段，已用 NULL 占位，请人工核对："
                    + "、".join(null_columns)
                )
            if strict_active:
                # A · 请求列完整性
                if requested_columns:
                    output_names = [
                        name for name in _outer_output_names(outer_select) if name
                    ]
                    missing_out: list[str] = []
                    try:
                        from app.services import example_match

                        target_ds = ds_id
                        if target_ds is None:
                            target_ds = schema_context.default_ds_id()
                        groups = list(example_match._BUILTIN_COLUMN_SYNONYMS)
                        groups += example_match._load_glossary_groups(target_ds)
                        normalized_groups: list[set[str]] = []
                        for group in groups:
                            normalized = {
                                example_match._norm(member)
                                for member in group
                                if example_match._norm(member)
                            }
                            if normalized:
                                normalized_groups.append(normalized)
                        for requested in requested_columns:
                            if not any(
                                example_match._column_matches(
                                    requested, output, normalized_groups
                                )
                                for output in output_names
                            ):
                                missing_out.append(requested)
                    except Exception:  # noqa: BLE001 - 守卫辅助失败不误拦
                        logger.warning("语义守卫列匹配失败，跳过请求列检查", exc_info=True)
                        missing_out = []
                    if missing_out:
                        errors.append(
                            f"缺少用户要求的输出列：{'、'.join(missing_out)}，"
                            "请补齐并按用户中文名起别名（确实无来源的列可写 NULL AS 列名 并在 assumptions 说明）"
                        )
                # B · 组织编号过滤落地（动态列出缺失编号，不硬编码）
                if org_nos:
                    stripped_sql = strip_comments(sql)
                    missing_orgs = [org_no for org_no in org_nos if org_no not in stripped_sql]
                    if missing_orgs:
                        errors.append(
                            "SQL 缺少用户指定的组织编号过滤条件："
                            f"{'、'.join(missing_orgs)}（如 org_no LIKE '{missing_orgs[0]}%'），请补充"
                        )

    # 读取快照（用于多 Schema default_schema 提示和大表必填过滤字段校验）
    snapshot = None
    if (
        ds_id is not None
        or schema_context._loaded
        or "get_snapshot" in schema_context.__dict__
    ):
        try:
            snapshot = schema_context.get_snapshot(ds_id)
        except Exception:  # noqa: BLE001 - 快照读取失败不阻断校验
            snapshot = None
    default_schema = snapshot.default_schema if snapshot is not None else ""

    # ④ 表名白名单（白名单为空时跳过，便于知识库没导入时系统仍能跑）
    if whitelist:
        known_tables = {name.lower(): name for name in whitelist}
        multi_schema = is_multi_schema(whitelist.keys())
        for table in tables:
            if multi_schema and "." not in table:
                resolved = resolve_table_name(table, known_tables, default_schema)
                if resolved:
                    errors.append(f"表 {table} 缺少库名前缀，请写成 {resolved}")
                else:
                    errors.append(f"表 {table} 不在当前知识库允许范围内")
            elif table.lower() not in known_tables:
                errors.append(f"表 {table} 不存在{_available_tables_hint(whitelist)}")

        # ⑤ 字段白名单
        errors.extend(_check_columns(expression, whitelist))
    else:
        warnings.append("字段白名单为空（知识库未导入），已跳过表/字段校验")

    # ⑤-b 大表必填过滤字段检查（t_table_dict.required_filter_cols）
    if snapshot is not None:
        errors.extend(_check_required_filters(expression, tables, snapshot))

    # 没写 LIMIT 只提醒，执行时外层包装（不修改原 SQL）
    if expression.find(exp.Limit) is None:
        warnings.append("SQL 未写 LIMIT，试跑时会外层包装 LIMIT（原 SQL 不修改）")

    errors = _dedupe(errors)
    warnings = _dedupe(warnings)
    return GuardResult(
        ok=not errors,
        errors=errors,
        warnings=warnings,
        tables=tables,
        parse_ok=True,
        verified=not errors,
        sql=sql,
        null_columns=null_columns,
    )


# ---------- AST 辅助 ----------
def _outer_select(expression: exp.Expression) -> exp.Select | None:
    """最外层 SELECT；最外层是 UNION 时取第一个分支。"""
    if isinstance(expression, exp.Select):
        return expression
    if isinstance(expression, exp.Union):
        left = expression.this
        if isinstance(left, exp.Select):
            return left
        if isinstance(left, exp.Union):
            return _outer_select(left)
    return expression.find(exp.Select)


def _outer_output_names(select_expr: exp.Select) -> list[str]:
    """最外层 SELECT 的输出列名（别名优先，其次裸列名）。"""
    names: list[str] = []
    for projection in select_expr.expressions:
        if isinstance(projection, exp.Alias):
            name = str(projection.alias or "")
        elif isinstance(projection, exp.Column):
            name = projection.name
        else:
            name = projection.alias_or_name
        names.append(name)
    return names


def _table_full_name(table: exp.Table) -> str:
    """提取表名：带库名前缀时返回 `db.table`，否则返回裸表名 `table`。"""
    name = (table.name or "").strip()
    if not name:
        return ""
    db = (table.db or "").strip()
    return f"{db}.{name}" if db else name


def _column_table_ref(column: exp.Column) -> str:
    """提取列的表限定符（小写）：支持 `alias.col` 和 `schema.table.col`。"""
    table = (column.table or "").strip()
    if not table:
        return ""
    db = (column.db or "").strip()
    return f"{db}.{table}".lower() if db else table.lower()


def _real_tables(expression: exp.Expression) -> list[str]:
    """提取 SQL 里真正访问的表（排除 CTE 名字；保留 schema.table 前缀）。"""
    cte_names = {cte.alias.lower() for cte in expression.find_all(exp.CTE) if cte.alias}
    tables: list[str] = []
    seen_lower: set[str] = set()
    for table in expression.find_all(exp.Table):
        name = (table.name or "").strip()
        if not name:
            continue
        if not table.db and name.lower() in cte_names:
            continue
        full = _table_full_name(table)
        if full.lower() not in seen_lower:
            seen_lower.add(full.lower())
            tables.append(full)
    return tables


def _output_aliases(expression: exp.Expression) -> set[str]:
    """收集 SELECT 里用 AS 定义过的输出别名（ORDER BY 里可能引用）。"""
    return {
        alias.alias.lower()
        for alias in expression.find_all(exp.Alias)
        if alias.alias
    }


def _scope_bindings(
    select_expr: exp.Select, cte_names: set[str]
) -> tuple[dict[str, str], set[str], set[str]]:
    """收集单个 SELECT 直接 FROM/JOIN 的表别名、派生表别名与真实表集合（不含嵌套子查询内部）。"""
    alias_map: dict[str, str] = {}
    derived_aliases: set[str] = set(cte_names)
    real_tables: set[str] = set()

    sources: list[exp.Expression] = []
    from_expr = select_expr.args.get("from_") or select_expr.args.get("from")
    if from_expr is not None:
        sources.append(from_expr)
    for join in select_expr.args.get("joins") or []:
        sources.append(join)

    for source in sources:
        for subquery in source.find_all(exp.Subquery):
            if subquery.find_ancestor(exp.Select) is not select_expr:
                continue
            if subquery.alias:
                derived_aliases.add(subquery.alias.lower())
        for table in source.find_all(exp.Table):
            if table.find_ancestor(exp.Select) is not select_expr:
                continue
            name = (table.name or "").strip()
            if not name:
                continue
            if not table.db and name.lower() in cte_names:
                derived_aliases.add((table.alias_or_name or name).lower())
                derived_aliases.add(name.lower())
                continue
            full = _table_full_name(table)
            real_tables.add(full.lower())
            alias_map[full.lower()] = full
            if table.alias:
                alias_map[table.alias.lower()] = full
            else:
                alias_map[name.lower()] = full

    return alias_map, derived_aliases, real_tables


def _check_required_filters(
    expression: exp.Expression,
    tables: list[str],
    snapshot,
) -> list[str]:
    """大表必填过滤字段校验：引用的表若有 required_filter_cols，须至少命中一列于 WHERE 或 JOIN ON。"""
    req_map: dict[str, tuple[str, list[str]]] = {
        table.table_name.lower(): (table.table_name, list(table.required_filter_cols))
        for table in getattr(snapshot, "tables", []) or []
        if getattr(table, "required_filter_cols", None)
    }
    if not req_map:
        return []

    cte_names = {cte.alias.lower() for cte in expression.find_all(exp.CTE) if cte.alias}
    scope_cache: dict[int, tuple[dict[str, str], set[str], set[str]]] = {}

    def get_scope(select_expr: exp.Select) -> tuple[dict[str, str], set[str], set[str]]:
        key = id(select_expr)
        cached = scope_cache.get(key)
        if cached is None:
            cached = _scope_bindings(select_expr, cte_names)
            scope_cache[key] = cached
        return cached

    predicate_roots: list[exp.Expression] = list(expression.find_all(exp.Where))
    for join in expression.find_all(exp.Join):
        on_expr = join.args.get("on")
        if on_expr is not None:
            predicate_roots.append(on_expr)

    filtered_by_table: dict[str, set[str]] = {}
    derived_filtered_cols: set[str] = set()

    for root in predicate_roots:
        for column in root.find_all(exp.Column):
            col_name = (column.name or "").strip().lower()
            if not col_name:
                continue
            table_ref = _column_table_ref(column)
            scope = column.find_ancestor(exp.Select)
            if table_ref:
                real: str | None = None
                is_derived = False
                cursor = scope
                while cursor is not None:
                    s_aliases, s_derived, _ = get_scope(cursor)
                    if table_ref in s_aliases:
                        real = s_aliases[table_ref]
                        break
                    if table_ref in s_derived:
                        is_derived = True
                        break
                    cursor = cursor.find_ancestor(exp.Select)
                if real is not None:
                    filtered_by_table.setdefault(real.lower(), set()).add(col_name)
                elif is_derived:
                    derived_filtered_cols.add(col_name)
            else:
                cursor = scope
                while cursor is not None:
                    _, s_derived, s_tables = get_scope(cursor)
                    for tbl in s_tables:
                        filtered_by_table.setdefault(tbl, set()).add(col_name)
                    if s_derived:
                        derived_filtered_cols.add(col_name)
                    cursor = cursor.find_ancestor(exp.Select)

    errors: list[str] = []
    for table in tables:
        entry = req_map.get(table.lower())
        if entry is None:
            continue
        display_table, req_cols = entry
        hit_cols = filtered_by_table.get(table.lower(), set()) | derived_filtered_cols
        if not any(col.lower() in hit_cols for col in req_cols):
            cols_text = "、".join(req_cols)
            errors.append(
                f"大表 {display_table} 缺少必填过滤条件（请至少按以下字段之一过滤：{cols_text}）"
            )
    return errors


def _check_columns(expression: exp.Expression, whitelist: dict[str, set[str]]) -> list[str]:
    """按 SELECT 作用域检查所有列引用是否在白名单里（避免并行子查询同名别名互相覆盖）。"""
    errors: list[str] = []

    # 大小写不敏感的字段集合
    columns_lower: dict[str, set[str]] = {
        table.lower(): {column.lower() for column in columns}
        for table, columns in whitelist.items()
    }
    multi_schema = is_multi_schema(whitelist.keys())

    cte_names = {cte.alias.lower() for cte in expression.find_all(exp.CTE) if cte.alias}

    # 全局兜底映射（仅当列不在任何 SELECT 作用域内，例如挂在顶层 UNION 的 ORDER BY）
    global_derived: set[str] = set(cte_names) | {
        subquery.alias.lower()
        for subquery in expression.find_all(exp.Subquery)
        if subquery.alias
    }
    global_alias_map: dict[str, str] = {}
    for table in expression.find_all(exp.Table):
        name = (table.name or "").strip()
        if not name or (not table.db and name.lower() in cte_names):
            continue
        full = _table_full_name(table)
        global_alias_map[full.lower()] = full
        if table.alias:
            global_alias_map[table.alias.lower()] = full
        else:
            global_alias_map[name.lower()] = full

    real_tables = {name.lower() for name in _real_tables(expression)}
    union_columns: set[str] = set()
    for table in real_tables:
        union_columns |= columns_lower.get(table, set())
    output_aliases = _output_aliases(expression)

    scope_cache: dict[int, tuple[dict[str, str], set[str], set[str]]] = {}

    def get_scope(select_expr: exp.Select) -> tuple[dict[str, str], set[str], set[str]]:
        key = id(select_expr)
        cached = scope_cache.get(key)
        if cached is None:
            cached = _scope_bindings(select_expr, cte_names)
            scope_cache[key] = cached
        return cached

    warnings: list[str] = []
    checked: set[tuple[int, str, str]] = set()
    for column in expression.find_all(exp.Column):
        column_name = column.name
        if not column_name:
            continue
        table_ref = _column_table_ref(column)
        scope = column.find_ancestor(exp.Select)
        key = (id(scope) if scope is not None else 0, table_ref, column_name.lower())
        if key in checked:
            continue
        checked.add(key)

        # 引用 SELECT 别名（ORDER BY 客户名称）
        if not table_ref and column_name.lower() in output_aliases:
            continue

        if table_ref:
            real: str | None = None
            is_derived = False
            cursor = scope
            while cursor is not None:
                s_aliases, s_derived, _ = get_scope(cursor)
                if table_ref in s_aliases:
                    real = s_aliases[table_ref]
                    break
                if table_ref in s_derived:
                    is_derived = True
                    break
                cursor = cursor.find_ancestor(exp.Select)

            if real is None and not is_derived and scope is None:
                if table_ref in global_alias_map:
                    real = global_alias_map[table_ref]
                elif table_ref in global_derived:
                    is_derived = True

            if real is None:
                if is_derived:
                    warnings.append(f"字段 {table_ref}.{column_name} 属于派生表，无法静态校验（试跑兜底）")
                else:
                    warnings.append(f"字段 {table_ref}.{column_name} 无法解析所属表（试跑兜底）")
                continue
            if multi_schema and "." not in real and real.lower() not in columns_lower:
                # 缺少库名前缀的表已在表名白名单阶段报错，不再重复报字段不存在
                continue
            if column_name.lower() not in columns_lower.get(real.lower(), set()):
                errors.append(
                    f"字段 {real}.{column_name} 不存在{_available_columns_hint(real, whitelist)}"
                )
            continue

        # 无表前缀：优先按当前及祖先 SELECT 作用域可见表检查；有派生表来源时放行交试跑兜底
        if scope is not None:
            visible_tables: set[str] = set()
            has_derived = False
            cursor = scope
            while cursor is not None:
                _, s_derived, s_tables = get_scope(cursor)
                visible_tables |= s_tables
                if s_derived:
                    has_derived = True
                cursor = cursor.find_ancestor(exp.Select)
            if multi_schema and visible_tables and all(
                "." not in tbl and tbl not in columns_lower for tbl in visible_tables
            ):
                continue
            visible_cols: set[str] = set()
            for table in visible_tables:
                visible_cols |= columns_lower.get(table, set())
            if column_name.lower() in visible_cols or has_derived:
                continue
            errors.append(
                f"字段 {column_name} 不存在{_available_columns_hint(None, whitelist)}"
            )
            continue

        if column_name.lower() not in union_columns:
            errors.append(
                f"字段 {column_name} 不存在{_available_columns_hint(None, whitelist)}"
            )
    return errors


# ---------- 降级校验 ----------
def _degraded_check(sql: str, whitelist: dict[str, set[str]]) -> GuardResult:
    """sqlglot 解析失败时的兜底：用 \b(\\w+)\\.(\\w+)\b 正则做字段校验。"""
    warnings = ["SQL 语法解析失败，已降级为正则校验（建议人工核对）"]
    cleaned = _cleaned(sql)

    if not whitelist:
        warnings.append("字段白名单为空（知识库未导入），已放行")
        return GuardResult(ok=True, warnings=warnings, parse_ok=False, verified=False, sql=sql)

    # 从 FROM / JOIN 后提取表名与别名（兼容单 Schema 与多 Schema `schema.table`）
    wl_lower = {name.lower(): name for name in whitelist}
    alias_to_table: dict[str, str] = {}
    for raw_name, raw_alias in re.findall(
        r"(?is)\b(?:from|join)\s+([`\w.]+)(?:\s+(?:as\s+)?([`\w]+))?", cleaned
    ):
        schema_part, bare_part = split_table_name(raw_name)
        qualified = f"{schema_part}.{bare_part}" if schema_part else bare_part
        table = wl_lower.get(qualified.lower()) or wl_lower.get(bare_part.lower()) or bare_part
        if table.lower() in wl_lower:
            alias_to_table[table.lower()] = table
            if not raw_alias:
                alias_to_table[bare_part.lower()] = table
        alias = (raw_alias or "").strip("`").lower()
        if alias and alias not in {
            "where", "on", "join", "group", "order", "limit", "having",
            "inner", "left", "right", "full", "cross", "union", "as",
        }:
            alias_to_table[alias] = table

    errors: list[str] = []
    tables_seen: list[str] = []
    for raw_alias, column_name in re.findall(r"\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)\b", cleaned):
        table = alias_to_table.get(raw_alias.lower())
        if table is None:
            continue  # 无法确定归属，放行
        if table not in tables_seen:
            tables_seen.append(table)
        available = {column.lower() for column in whitelist.get(table, set())}
        if column_name.lower() not in available:
            errors.append(
                f"字段 {table}.{column_name} 不存在{_available_columns_hint(table, whitelist)}"
            )

    if errors:
        return GuardResult(
            ok=False,
            errors=_dedupe(errors),
            warnings=warnings,
            tables=tables_seen,
            parse_ok=False,
            verified=False,
            sql=sql,
        )
    warnings.append("降级校验未发现明显问题，已放行（最终以试跑结果为准）")
    return GuardResult(
        ok=True,
        warnings=warnings,
        tables=tables_seen,
        parse_ok=False,
        verified=False,
        sql=sql,
    )


def _dedupe(items: list[str]) -> list[str]:
    """去重且保持顺序。"""
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
