"""SQL 展示格式化（M20）：给前台一份「好看」的 DBA 风格 MySQL SQL，不改语义并兼容 Apache Doris。

- 基于 sqlglot MySQL AST 定制美化方言：
  1) 2 参数 COALESCE / IFNULL 统一保持 MySQL 惯用的 IFNULL(a, b)（不再改写成 COALESCE）；
  2) 去掉表/子查询别名多余的 AS（保留列别名 AS 中文名）；
  3) WHERE 顶层 AND 条件逐行对齐换行，贴近 Navicat / DBA 阅读习惯；
  4) 兼容 Apache Doris 数仓语法：
     - GROUP_CONCAT 默认逗号分隔时省略 SEPARATOR ','（避免旧版 Doris 报 Encountered: IDENTIFIER）；
     - CURRENT_DATE 统一带括号 CURRENT_DATE()；
     - INTERVAL 整数偏移不加单引号（INTERVAL 1 YEAR 而非 INTERVAL '1' YEAR）；
- lru_cache 缓存（同一批历史消息会重复请求）；
- 任何解析/生成异常都降级返回原文（只记 warning，不影响展示）。
"""

import logging
import re
from functools import lru_cache

import sqlglot
from sqlglot import exp
from sqlglot.dialects.mysql import MySQL

logger = logging.getLogger(__name__)
_INT_STR_RE = re.compile(r"-?\d+")


def _flatten_and(node: exp.Expression) -> list[exp.Expression]:
    """把顶层连续的 AND 树展平为有序条件列表（不拆括号内或 BETWEEN ... AND ...）。"""
    if isinstance(node, exp.And):
        return _flatten_and(node.this) + _flatten_and(node.expression)
    return [node]


def _groupconcat_sql(generator: MySQL.Generator, expression: exp.GroupConcat) -> str:
    """GROUP_CONCAT 默认逗号分隔时不注入 SEPARATOR ','，同时兼容 MySQL 与 Apache Doris。"""
    this_sql = generator.sql(expression, "this")
    sep = expression.args.get("separator")
    if sep is None or (isinstance(sep, exp.Literal) and sep.is_string and sep.this == ","):
        return f"GROUP_CONCAT({this_sql})"
    return f"GROUP_CONCAT({this_sql} SEPARATOR {generator.sql(sep)})"


class _PrettyMySQLDialect(MySQL):
    """贴近 MySQL / Navicat DBA 习惯且兼容 Apache Doris 的展示美化方言（与原 SQL 100% AST 语义等价）。"""

    class Generator(MySQL.Generator):
        TRANSFORMS = {
            **MySQL.Generator.TRANSFORMS,
            exp.GroupConcat: _groupconcat_sql,
            exp.CurrentDate: lambda self, e: "CURRENT_DATE()",
        }

        def table_sql(self, expression: exp.Table, sep: str = " ") -> str:
            return super().table_sql(expression, sep=" ")

        def subquery_sql(self, expression: exp.Subquery, sep: str = " ") -> str:
            return super().subquery_sql(expression, sep=" ")

        def coalesce_sql(self, expression: exp.Coalesce) -> str:
            # MySQL 2 参数 COALESCE / IFNULL 统一展示为 IFNULL(a, b)，多参数保留 COALESCE
            if len(expression.expressions) == 1:
                return self.func("IFNULL", expression.this, expression.expressions[0])
            return self.func("COALESCE", expression.this, *expression.expressions)

        def interval_sql(self, expression: exp.Interval) -> str:
            # INTERVAL '1' YEAR -> INTERVAL 1 YEAR（纯整数偏移不加引号，兼容 Doris）
            val = expression.this
            if isinstance(val, exp.Literal) and val.is_string and _INT_STR_RE.fullmatch(val.this):
                patched = expression.copy()
                patched.set("this", exp.Literal.number(val.this))
                return super().interval_sql(patched)
            return super().interval_sql(expression)

        def where_sql(self, expression: exp.Where) -> str:
            cond = expression.this
            if cond is None:
                return ""
            parts = _flatten_and(cond)
            if len(parts) <= 1:
                return super().where_sql(expression)
            rendered = [self.sql(part) for part in parts]
            body = f"{rendered[0]}\n" + "\n".join(f"AND {item}" for item in rendered[1:])
            return f"{self.seg('WHERE')}{self.sep()}{self.indent(body)}"


_PRETTY_DIALECT = _PrettyMySQLDialect()


@lru_cache(maxsize=1024)
def pretty_sql(sql: str) -> str:
    """返回 DBA 风格格式化后的 SQL（仅差空白与等价写法）；失败原样返回输入，空串返回 ""。"""
    if sql is None:
        return ""
    text = str(sql).strip()
    if not text:
        return ""
    try:
        expressions = [item for item in sqlglot.parse(text, read="mysql") if item is not None]
        if not expressions:
            return text
        generator = _PRETTY_DIALECT.generator(pretty=True)
        pretty = ";\n".join(generator.generate(expr) for expr in expressions).strip()
        return pretty or text
    except Exception:  # noqa: BLE001 - 展示层不允许抛错
        logger.warning("SQL 格式化失败，降级原文：%s", text[:120], exc_info=True)
        return sql if isinstance(sql, str) else text
