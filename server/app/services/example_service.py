"""范例库检索：从 t_sql_example 里找出跟当前问题最像的几条 SQL（few-shot）。

打分公式（docs/02 §4.5、docs/03 §2.5）：
    score = 3 × 问题关键词重合数 + 2 × 业务域命中 + 2 × 表名/字段名命中 + 1 × 归一化使用次数
中文用 2-gram 做粗糙匹配，够用且可解释（一期不上向量库）。
"""

import logging
import re
from dataclasses import dataclass, field

from sqlalchemy import select, update
import sqlglot
from sqlglot import exp

from app.core.db import PlatformSession
from app.models import SqlExample
from app.services.schema_context import schema_context
from app.services.schema_utils import resolve_table_name, split_table_name
from app.services.text_utils import keyword_overlap

logger = logging.getLogger(__name__)

# 检索取前 3 条，分数 ≥1 才注入
TOP_N = 3
MIN_SCORE = 1.0

# 业务域关键词：问题里出现这些词就算命中该业务域
DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "电费": ["电费", "欠费", "欠缴", "应收", "实收", "违约金", "滞纳金", "回收率"],
    "电量": ["电量", "用电量", "用电"],
    "电费电量": ["电费", "电量", "售电量", "售电费", "结算电量", "结算电费"],
    "客户档案": ["客户", "用户类型", "档案", "客户名称", "状态"],
    "计量": ["计量", "表计", "电能表", "表计装置", "装置"],
    "台区": ["台区", "线损", "供电量", "售电量", "容量"],
    "采集": ["采集", "曲线", "负荷", "日冻结", "示数", "巡测", "终端", "信道", "抄通率", "电压", "电流", "功率"],
    "费控": ["费控", "远程费控", "停电", "送电", "复电", "合闸", "跳闸", "充值", "剩余金额", "剩余电量", "透支"],
    "缴费": ["缴费", "支付", "微信", "网厅", "对账", "绑定", "订单", "预付费", "购电"],
}

@dataclass
class ExampleHit:
    """一条命中的范例。"""

    id: int
    question: str
    sql_text: str
    domain: str | None
    tables: list[str] = field(default_factory=list)
    score: float = 0.0


def _extract_tables(row: SqlExample) -> list[str]:
    """范例用到的表：优先 tables_used，没有就用 sqlglot 从 SQL 里提取（保留 schema.table）。"""
    if row.tables_used:
        return [item.strip() for item in re.split(r"[,，\s]+", row.tables_used) if item.strip()]
    text = (row.sql_text or "").strip()
    if not text:
        return []
    try:
        tree = sqlglot.parse_one(text, dialect="mysql")
        cte_names = {
            cte.alias.lower()
            for cte in tree.find_all(exp.CTE)
            if getattr(cte, "alias", None)
        }
        tables: set[str] = set()
        for table in tree.find_all(exp.Table):
            name = (table.name or "").strip()
            if not name:
                continue
            if not table.db and name.lower() in cte_names:
                continue
            db_part = (table.db or "").strip()
            tables.add(f"{db_part}.{name}".lower() if db_part else name.lower())
        if tables:
            return sorted(tables)
    except Exception:  # noqa: BLE001 - 解析失败走正则兜底
        pass
    fallback: set[str] = set()
    for match in re.finditer(r"(?is)\b(?:from|join)\s+([`\w\.]+)", text):
        schema, bare = split_table_name(match.group(1))
        if bare:
            fallback.add(f"{schema}.{bare}".lower() if schema else bare.lower())
    return sorted(fallback)


def _domain_hit(question: str, domain: str | None) -> bool:
    """问题是否命中这条范例的业务域。"""
    if not domain:
        return False
    if domain in question:
        return True
    return any(word in question for word in DOMAIN_KEYWORDS.get(domain, []))


def search(
    question: str,
    top_n: int = TOP_N,
    min_score: float = MIN_SCORE,
    ds_id: int | None = None,
) -> list[ExampleHit]:
    """检索与问题最相似的范例（只检索当前知识库的范例，避免跨库污染）。"""
    if not question:
        return []
    if ds_id is None:
        ds_id = schema_context.default_ds_id()

    try:
        with PlatformSession() as db:
            stmt = select(SqlExample).where(SqlExample.enabled == 1)
            if ds_id is not None:
                stmt = stmt.where(SqlExample.ds_id == ds_id)
            rows = db.scalars(stmt.order_by(SqlExample.id)).all()
            row_list = list(rows)
    except Exception:  # noqa: BLE001 - 范例库读失败不影响主流程
        logger.warning("读取范例库失败，本次不注入范例", exc_info=True)
        return []

    display_names = {
        table.table_name.lower(): (table.business_name or table.table_name)
        for table in schema_context.get_tables(ds_id)
    }
    default_schema = schema_context.get_db_schema(ds_id)
    known_names = {key: key for key in display_names}

    hits: list[ExampleHit] = []
    for row in row_list:
        # 1) 问题关键词重合（2-gram），最多算 5 个避免长问题刷分
        overlap = min(keyword_overlap(question, row.question), 5)
        score = 3.0 * overlap

        # 2) 业务域命中
        if _domain_hit(question, row.domain):
            score += 2.0

        # 3) 表名/字段名命中：范例用到的表，其中文名与问题有 2-gram 重合
        tables = _extract_tables(row)
        table_labels = [
            display_names.get(
                resolve_table_name(table, known_names, default_schema) or table.lower(),
                table,
            )
            for table in tables
        ]
        if any(keyword_overlap(question, label) >= 1 for label in table_labels):
            score += 2.0

        # 4) 归一化使用次数（最多加 1 分）
        score += min(row.usage_count or 0, 10) / 10.0

        if score >= min_score:
            hits.append(
                ExampleHit(
                    id=row.id,
                    question=row.question,
                    sql_text=row.sql_text,
                    domain=row.domain,
                    tables=tables,
                    score=round(score, 2),
                )
            )

    hits.sort(key=lambda item: (-item.score, item.id))
    return hits[:top_n]


def increment_usage(example_ids: list[int]) -> None:
    """范例被注入 prompt 后使用次数 +1（用于后续排序）。"""
    if not example_ids:
        return
    try:
        with PlatformSession() as db:
            db.execute(
                update(SqlExample)
                .where(SqlExample.id.in_(example_ids))
                .values(usage_count=SqlExample.usage_count + 1)
            )
            db.commit()
    except Exception:  # noqa: BLE001
        logger.warning("更新范例使用次数失败（不影响本次生成）", exc_info=True)
