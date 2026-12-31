"""提示词组装：把模板、schema、业务口径、范例、多轮历史拼成消息列表。

模板存在 t_prompt_template（可在管理端改，不用改代码），占位符：
- GENERATE: {schema} {glossary} {examples}
- REPAIR:   {question} {lastSql} {error} {relevantSchema}

注意：模板尾部含 JSON 示例（{"sql":...}），所以占位符替换必须用字符串 replace，
不能用 str.format（会把 JSON 花括号当占位符而报错）。
"""

import json
import logging
import re
from dataclasses import dataclass, field

from sqlalchemy import select

from app.core.config import settings
from app.core.db import PlatformSession
from app.models import Glossary, PromptTemplate
from app.services import example_match, example_service
from app.services.example_service import ExampleHit
from app.services.schema_context import KEY_COLUMNS, schema_context
from app.services.schema_utils import resolve_table_name
from app.services.text_utils import estimate_tokens

logger = logging.getLogger(__name__)

# 单次 prompt 总预算。大知识库（epmp）schema 预算 16000，加上组织/口径/范例/规则后
# 12000 仍会把表结构裁掉（M10 实测），所以整体放宽到 18000；demo 小库远用不到。
MAX_PROMPT_TOKENS = 18000

# 多轮对话最多带几轮历史（docs/02 §3：最近 2 轮）
MAX_HISTORY_ROUNDS = 2

_EMPTY_GLOSSARY = "（本次未命中业务口径）"
_EMPTY_EXAMPLES = "（本次没有匹配到范例）"


@dataclass
class PromptBuildResult:
    """组装好的一次请求。"""

    messages: list[dict]
    schema_text: str
    glossary_text: str
    examples_text: str
    orgs_text: str = ""
    examples: list[ExampleHit] = field(default_factory=list)
    token_estimate: int = 0
    # 为了压到 token 预算做了哪些裁剪（日志/排查用）
    trimmed: list[str] = field(default_factory=list)
    # 案例驱动（M29-A）：请求列 / 命中案例摘要 / 全部案例都没覆盖的列（仅日志）
    requested_columns: list[str] = field(default_factory=list)
    matched_examples: list[dict] = field(default_factory=list)
    missing_columns: list[str] = field(default_factory=list)


def load_template(code: str, ds_id: int | None = None) -> str:
    """从数据库读提示词模板。

    O8：ds_id 非空时优先取库级模板 `{code}_DS_{ds_id}`，不存在/为空则回退全局 `{code}`。
    """
    with PlatformSession() as db:
        if ds_id is not None:
            ds_row = db.scalars(
                select(PromptTemplate).where(
                    PromptTemplate.code == f"{code}_DS_{ds_id}"
                )
            ).first()
            if ds_row is not None and ds_row.content:
                return ds_row.content
        row = db.scalars(select(PromptTemplate).where(PromptTemplate.code == code)).first()
    if row is None or not row.content:
        raise RuntimeError(f"提示词模板 {code} 不存在，请重新执行数据库迁移（alembic upgrade head）")
    return row.content


def _fill(template: str, **values: str) -> str:
    """替换模板占位符（不用 format，避免模板里的 JSON 花括号报错）。"""
    for key, value in values.items():
        template = template.replace("{" + key + "}", value)
    return template


def _estimate_messages(messages: list[dict]) -> int:
    return sum(estimate_tokens(message.get("content") or "") for message in messages)


# ---------- 业务口径 ----------
def build_glossary_context(
    question: str, ds_id: int | None = None
) -> tuple[str, list[str], list[str]]:
    """按问题命中的术语拼业务口径段，并返回关联表名列表。

    返回 (完整文本, 每一行组成的列表, related_tables)。
    ds_id 为 None 时用默认知识库；口径范围 = 全局口径（ds_id=0）+ 当前库专属口径，
    同名词以库专属为准（M8）。
    """
    if ds_id is None:
        ds_id = schema_context.default_ds_id()
    try:
        with PlatformSession() as db:
            stmt = select(Glossary).where(Glossary.enabled == 1)
            rows = db.scalars(stmt.order_by(Glossary.id)).all()
            row_list = list(rows)
    except Exception:  # noqa: BLE001 - 口径读失败不影响主流程
        logger.warning("读取口径字典失败，本次不注入口径", exc_info=True)
        return _EMPTY_GLOSSARY, [], []

    # 全局口径（ds_id=0） + 当前库口径；同 term 库专属覆盖全局
    by_term: dict[str, Glossary] = {}
    order: list[str] = []
    for row in row_list:
        if row.ds_id == 0:
            if row.term not in by_term:
                by_term[row.term] = row
                order.append(row.term)
        elif row.ds_id == ds_id:
            if row.term not in by_term:
                order.append(row.term)
            by_term[row.term] = row
    row_list = [by_term[term] for term in order]

    lines: list[str] = []
    related_tables: list[str] = []
    seen_tables: set[str] = set()
    for row in row_list:
        synonyms = [item.strip() for item in (row.synonyms or "").split(",") if item.strip()]
        if row.term not in question and not any(word in question for word in synonyms):
            continue
        text = f"- {row.term}"
        if synonyms:
            text += f"（同义词：{'、'.join(synonyms)}）"
        text += f"：{row.definition}"
        if row.sql_hint:
            text += f"\n  写法：{row.sql_hint}"
        if row.related_tables:
            text += f"（涉及表：{row.related_tables}）"
            for name in re.split(r"[,，;；\s]+", row.related_tables):
                cleaned = name.strip()
                if cleaned and cleaned.lower() not in seen_tables:
                    seen_tables.add(cleaned.lower())
                    related_tables.append(cleaned)
        lines.append(text)

    if not lines:
        return _EMPTY_GLOSSARY, [], []
    return "\n".join(lines), lines, related_tables


def build_glossary_text(
    question: str, ds_id: int | None = None
) -> tuple[str, list[str]]:
    """兼容旧调用：返回 (完整文本, 每一行组成的列表)。"""
    text, lines, _tables = build_glossary_context(question, ds_id=ds_id)
    return text, lines


# ---------- 范例 ----------
def format_examples(hits: list[ExampleHit]) -> str:
    """把范例拼成 few-shot 文本。"""
    if not hits:
        return _EMPTY_EXAMPLES
    blocks = []
    for index, hit in enumerate(hits, start=1):
        block = f"【范例 {index}】问题：{hit.question}"
        if hit.domain:
            block += f"（业务域：{hit.domain}）"
        block += f"\nSQL：\n{hit.sql_text.strip()}"
        blocks.append(block)
    return "\n\n".join(blocks)


def _merge_case_table_columns(
    match: example_match.MatchResult, ds_id: int | None
) -> dict[str, set[str]]:
    """命中案例引用列闭包并集；只保留核心池表。"""
    whitelist = schema_context.get_whitelist(ds_id)
    pool_names = {name.lower(): name for name in whitelist}
    default_schema = schema_context.get_db_schema(ds_id)
    merged: dict[str, set[str]] = {}
    for example in match.matched:
        referenced = example.referenced or example_match.extract_referenced_columns(
            example.sql_text, ds_id
        )
        for table_name, columns in referenced.items():
            actual = resolve_table_name(table_name, pool_names, default_schema)
            if actual is None:
                logger.warning(
                    "案例 %s 引用的表 %s 不在核心池，跳过（不自动改池）", example.id, table_name
                )
                continue
            merged.setdefault(actual, set()).update(columns)
    return merged


def _key_columns_for(table_name: str, ds_id: int | None) -> set[str]:
    """某表在字典里存在且属于 KEY_COLUMNS 的列；没有键列时退回第一列。"""
    key_names = {name.lower() for name in KEY_COLUMNS}
    tables = schema_context.get_tables(ds_id)
    lookup = {table.table_name.lower(): table for table in tables}
    resolved = resolve_table_name(
        table_name, {key: key for key in lookup}, schema_context.get_db_schema(ds_id)
    )
    table = lookup.get(resolved) if resolved else None
    if table is None:
        return set()
    keys = {
        column.column_name
        for column in table.columns
        if column.column_name.lower() in key_names
    }
    if keys:
        return keys
    return {table.columns[0].column_name} if table.columns else set()


def _case_example_hits(
    question: str,
    match: example_match.MatchResult,
    ds_id: int | None,
) -> list[ExampleHit]:
    """命中案例优先，再补现有检索结果，最多 3 条。"""
    hits: list[ExampleHit] = []
    seen: set[int] = set()
    for item in match.matched:
        if item.id in seen:
            continue
        seen.add(item.id)
        hits.append(
            ExampleHit(
                id=item.id,
                question=item.question,
                sql_text=item.sql_text,
                domain=item.domain,
                tables=list(item.referenced.keys()),
                score=item.score,
            )
        )
    for hit in example_service.search(question, ds_id=ds_id):
        if hit.id in seen:
            continue
        seen.add(hit.id)
        hits.append(hit)
        if len(hits) >= 3:
            break
    return hits[:3]


# ---------- O11-A：两阶段选表规划 ----------
def build_table_plan_messages(
    question: str,
    missing_columns: list[str] | None,
    ds_id: int | None,
    glossary_text: str = "",
    table_catalog: str | None = None,
) -> list[dict]:
    """构造 PLAN_TABLES 选表规划请求（system+user，严格 JSON 输出）。"""
    catalog = (
        table_catalog
        if table_catalog is not None
        else schema_context.build_table_catalog(ds_id)
    )
    system = (
        "你是电力营销数据表规划助手。请根据用户问题与缺失列，从下面的核心表目录中挑选回答问题所需的表，"
        "最多 8 张，只能选择目录中出现的表名。\n"
        "请严格只返回一个 json 对象（不要 markdown 代码块、不要多余解释），格式："
        '{"tables": ["表名1", "表名2"], "reason": "一句话说明选表理由"}。\n\n'
        "## 核心表目录（表名 | 中文名 | 关键字段:中文名）\n" + catalog
    )
    if glossary_text and glossary_text != _EMPTY_GLOSSARY:
        system += "\n\n## 已命中业务口径\n" + glossary_text
    user = f"用户问题：{question}"
    if missing_columns:
        user += "\n缺失列（案例未覆盖，请优先挑选能提供这些列的表）：" + "、".join(
            missing_columns
        )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _plan_table_columns(
    plan_tables: list[str] | None, ds_id: int | None
) -> dict[str, set[str]]:
    """把 PLAN_TABLES 选中的表名转成 {表名: 全部已审核字段}（只保留核心池表）。"""
    if not plan_tables:
        return {}
    pool_names = {name.lower(): name for name in schema_context.get_whitelist(ds_id)}
    default_schema = schema_context.get_db_schema(ds_id)
    columns_by_table = {
        table.table_name.lower(): {
            column.column_name for column in table.columns
        }
        for table in schema_context.get_tables(ds_id)
        if table.pool_status == 1 and table.columns
    }
    result: dict[str, set[str]] = {}
    for raw_name in plan_tables:
        actual = resolve_table_name(str(raw_name), pool_names, default_schema)
        if actual is None:
            continue
        cols = columns_by_table.get(actual.lower())
        if cols:
            result[actual] = set(cols)
    return result


# ---------- GENERATE ----------
def build_generate_messages(
    question: str,
    history: list[dict] | None = None,
    ds_id: int | None = None,
    plan_tables: list[str] | None = None,
    prev_tables: list[str] | None = None,
) -> PromptBuildResult:
    """组装主生成请求的消息列表。

    参数：
        question: 用户问题
        history: 最近几轮问答，格式 [{"question": "...", "sql": "..."}]
        ds_id: 知识库（数据源）id；为空用默认库
        plan_tables: O11-A 两阶段 Step1 选出的核心表名；非空时并入本次 Schema
        prev_tables: 追问微调场景继承的上一轮核心表名
    """
    template = load_template("GENERATE", ds_id=ds_id)
    # M15 起不再注入【组织单位】字典：用户按标准格式提问时直接给 org_no，
    # 组织名称与编码的映射由前台「组织速查」页提供，模型不需要猜。
    # （schema_context.build_org_text 仍保留，供管理端/测试使用）
    orgs_text = ""
    glossary_text, glossary_lines, glossary_tables = build_glossary_context(
        question, ds_id=ds_id
    )

    requested_columns: list[str] = []
    matched_examples: list[dict] = []
    missing_columns: list[str] = []
    table_columns: dict[str, set[str]] | None = None
    schema_text: str | None = None
    hits: list[ExampleHit] | None = None
    plan_columns = _plan_table_columns(plan_tables, ds_id)
    # 追问微调：只保留属于当前 ds_id 核心池的上一轮表名（去重保序）
    prev_core: list[str] = []
    default_schema = schema_context.get_db_schema(ds_id)
    if prev_tables:
        prev_pool_names = {
            name.lower(): name for name in schema_context.get_whitelist(ds_id)
        }
        for raw_name in prev_tables:
            actual = resolve_table_name(str(raw_name), prev_pool_names, default_schema)
            if actual and actual not in prev_core:
                prev_core.append(actual)

    # 案例驱动（M29-A + O6）：请求列能命中案例时，用案例引用列闭包裁剪表结构。
    # 未命中 / 解析失败 / 开关关闭 → 完全回退旧逻辑。
    if settings.example_driven_schema:
        try:
            requested = example_match.parse_requested_columns(question)
            if requested:
                match = example_match.match_examples(question, requested, ds_id=ds_id)
                if match.matched:
                    merged = _merge_case_table_columns(match, ds_id)
                    if merged:
                        pool_names = {
                            name.lower(): name
                            for name in schema_context.get_whitelist(ds_id)
                        }
                        missing = match.missing_columns
                        # O6-2：缺失列定向反查，把命中表/字段并入闭包
                        recalled: dict = {}
                        if missing:
                            recalled = schema_context.recall_columns_for_missing(
                                missing,
                                ds_id=ds_id,
                                table_columns=merged,
                                glossary_tables=glossary_tables,
                            )
                            for table_name, columns in recalled.items():
                                actual = resolve_table_name(
                                    table_name, pool_names, default_schema
                                )
                                if actual is None:
                                    continue
                                merged.setdefault(actual, set()).update(columns)
                        # O6-1：命中口径的关联表（核心池内）并入闭包；已有表补键
                        related_core: list[str] = []
                        for raw_name in glossary_tables:
                            actual = resolve_table_name(
                                raw_name, pool_names, default_schema
                            )
                            if actual is None:
                                continue
                            related_core.append(actual)
                            merged.setdefault(actual, set()).update(
                                _key_columns_for(actual, ds_id)
                            )
                        # O11-A：Step1 选出的表并入本次 Schema（最多 8 张，全部核心池字段）
                        for table_name, columns in plan_columns.items():
                            merged.setdefault(table_name, set()).update(columns)
                        # 追问微调：继承上一轮已用的核心表（补关键列，并作为优先兜底表）
                        if prev_core:
                            for actual in prev_core:
                                merged.setdefault(actual, set()).update(
                                    _key_columns_for(actual, ds_id)
                                )
                        extra_tables = list(related_core)
                        for actual in prev_core:
                            if actual not in extra_tables:
                                extra_tables.append(actual)
                        # O6-3：缺失列为空 → 不补无关兜底整表；有缺失 → 最多 N 张（优先口径表）
                        # O11-A：两阶段已由 PLAN_TABLES 补入精准表（plan_columns 非空）时，
                        # 不再额外叠加兜底整表，避免规划表与兜底表叠加膨胀 Prompt。
                        fallback_limit = (
                            0
                            if (not missing or plan_columns)
                            else max(int(settings.example_fallback_table_limit), 0)
                        )
                        case_schema = schema_context.build_schema_text(
                            question=question,
                            ds_id=ds_id,
                            table_columns=merged,
                            fallback_limit=fallback_limit,
                            extra_tables=extra_tables,
                        )
                        table_columns = merged
                        schema_text = case_schema
                        hits = _case_example_hits(question, match, ds_id)
                        requested_columns = requested
                        matched_examples = [
                            {
                                "id": item.id,
                                "score": item.score,
                                "covered": item.covered,
                            }
                            for item in match.matched
                        ]
                        missing_columns = missing
                        logger.info(
                            "案例驱动：请求列 %s 个，命中案例 %s，注入表 %s 张（裁剪字段 %s 个），"
                            "缺失列反查 %s 张，口径关联表 %s，fallbackLimit=%s，缺列 %s",
                            len(requested_columns),
                            [item["id"] for item in matched_examples],
                            len(table_columns),
                            sum(len(columns) for columns in table_columns.values()),
                            len(recalled) if missing else 0,
                            related_core,
                            fallback_limit,
                            missing_columns,
                        )
                    else:
                        logger.warning("案例引用的表都不在核心池，回退旧逻辑")
        except Exception:  # noqa: BLE001 - 案例匹配失败不能影响生成
            logger.warning("案例驱动失败，回退旧逻辑", exc_info=True)

    if schema_text is None:
        if plan_columns:
            # O11-A：未命中案例但 PLAN_TABLES 选了表 → 以规划表作为 trimmed schema 注入
            if prev_core:
                for table_name in prev_core:
                    plan_columns.setdefault(table_name, set()).update(
                        _key_columns_for(table_name, ds_id)
                    )
                schema_text = schema_context.build_schema_text(
                    question=question,
                    ds_id=ds_id,
                    table_columns=plan_columns,
                    fallback_limit=0,
                    extra_tables=prev_core,
                )
            else:
                schema_text = schema_context.build_schema_text(
                    question=question,
                    ds_id=ds_id,
                    table_columns=plan_columns,
                    fallback_limit=0,
                )
            table_columns = plan_columns
        else:
            if prev_core:
                schema_text = schema_context.build_schema_text(
                    question=question,
                    ds_id=ds_id,
                    extra_tables=prev_core,
                )
            else:
                schema_text = schema_context.build_schema_text(question=question, ds_id=ds_id)
        hits = example_service.search(question, ds_id=ds_id)
    examples_text = format_examples(hits)
    history_rounds = list(history or [])[-MAX_HISTORY_ROUNDS:]

    trimmed: list[str] = []
    shrink_sizes = [6, 4, 3, 2, 1]

    def compose() -> tuple[list[dict], str]:
        system_content = _fill(
            template,
            schema=schema_text,
            glossary=glossary_text,
            examples=examples_text,
            orgs=orgs_text,
        )
        messages: list[dict] = [{"role": "system", "content": system_content}]
        for item in history_rounds:
            messages.append({"role": "user", "content": item.get("question") or ""})
            messages.append(
                {
                    "role": "assistant",
                    "content": json.dumps(
                        {
                            "sql": item.get("sql") or "",
                            "tables": item.get("tables") or [],
                        },
                        ensure_ascii=False,
                    ),
                }
            )
        if history_rounds:
            messages.append(
                {
                    "role": "user",
                    "content": (
                        f"{question}\n"
                        "（注：这是对上一轮查询的追问微调，请尽量基于上一轮 SQL 增量修改，不要无故改动无关部分。）"
                    ),
                }
            )
        else:
            messages.append({"role": "user", "content": question})
        return messages, system_content

    messages, system_content = compose()
    token_estimate = _estimate_messages(messages)

    # 超预算时按"最不重要的先删"的顺序裁剪：历史 → 范例 → 口径 → schema 表数
    while token_estimate > MAX_PROMPT_TOKENS:
        if history_rounds:
            history_rounds.pop(0)
            trimmed.append("history")
        elif hits:
            hits = hits[:-1]
            examples_text = format_examples(hits)
            trimmed.append("examples")
        elif len(glossary_lines) > 1:
            glossary_lines = glossary_lines[:-1]
            glossary_text = "\n".join(glossary_lines)
            trimmed.append("glossary")
        elif shrink_sizes and table_columns is None:
            size = shrink_sizes.pop(0)
            if question:
                table_names = schema_context.recall_tables(
                    question, top_n=max(size, 1), ds_id=ds_id
                )[:size]
            else:
                table_names = [
                    table.table_name
                    for table in schema_context.get_tables(ds_id)
                    if table.columns
                ][:size]
            schema_text = schema_context.build_schema_text(table_names=table_names, ds_id=ds_id)
            trimmed.append(f"schema:{size}")
        else:
            # 兜底：极端情况下直接截断 system 正文（正常不会走到）
            system_content = system_content[: MAX_PROMPT_TOKENS * 2]
            messages = [
                {"role": "system", "content": system_content},
                {"role": "user", "content": question},
            ]
            trimmed.append("hard-truncate")
            token_estimate = _estimate_messages(messages)
            break
        messages, system_content = compose()
        token_estimate = _estimate_messages(messages)

    if trimmed:
        logger.warning("prompt 超过 %s tokens，已裁剪：%s", MAX_PROMPT_TOKENS, trimmed)

    return PromptBuildResult(
        messages=messages,
        schema_text=schema_text,
        glossary_text=glossary_text,
        examples_text=examples_text,
        orgs_text=orgs_text,
        examples=hits,
        token_estimate=token_estimate,
        trimmed=trimmed,
        requested_columns=requested_columns,
        matched_examples=matched_examples,
        missing_columns=missing_columns,
    )


# ---------- REPAIR ----------
def build_repair_messages(
    question: str,
    last_sql: str,
    error: str,
    relevant_schema: str,
    ds_id: int | None = None,
    glossary_text: str = "",
    example_hint: str = "",
) -> list[dict]:
    """组装修复请求的消息列表（校验失败 / 试跑报错时用）。

    O8：ds_id 存在时优先 REPAIR_DS_{ds_id} 模板，否则回退 REPAIR。
    O10：可选附上首轮口径与参考范例；模板没有新占位符时拼在 relevantSchema 之后。
    """
    template = load_template("REPAIR", ds_id=ds_id)
    schema_block = relevant_schema
    if glossary_text and "{glossary}" not in template:
        schema_block += "\n\n## 业务口径\n" + glossary_text
    if example_hint and "{exampleHint}" not in template:
        schema_block += "\n\n## 参考范例\n" + example_hint
    system_content = _fill(
        template,
        question=question,
        lastSql=last_sql,
        error=error,
        relevantSchema=schema_block,
        glossary=glossary_text,
        exampleHint=example_hint,
    )
    return [
        {"role": "system", "content": system_content},
        {"role": "user", "content": "请按要求修正后重新输出 json。"},
    ]
