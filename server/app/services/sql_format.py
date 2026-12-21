"""SQL 展示格式化（M20）：给前台一份「好看」的 SQL，不改原文。

- 用 sqlglot.transpile(..., pretty=True) 生成多行文本
- lru_cache 缓存（同一批历史消息会重复请求）
- 任何解析/生成异常都降级返回原文（只记 warning，不影响展示）
"""

import logging
from functools import lru_cache

import sqlglot

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1024)
def pretty_sql(sql: str) -> str:
    """返回格式化后的 SQL（仅差空白）；失败原样返回输入，空串返回 ""。"""
    if sql is None:
        return ""
    text = str(sql).strip()
    if not text:
        return ""
    try:
        results = sqlglot.transpile(text, read="mysql", write="mysql", pretty=True)
        pretty = (results[0] if results else "").strip()
        return pretty or text
    except Exception:  # noqa: BLE001 - 展示层不允许抛错
        logger.warning("SQL 格式化失败，降级原文：%s", text[:120], exc_info=True)
        return sql if isinstance(sql, str) else text
