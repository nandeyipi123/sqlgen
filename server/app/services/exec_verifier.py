"""只读试跑验证：把生成的 SQL 放到业务库上真的跑一下（docs/02 §4.4）。

要点：
- 只读账号执行；连接池固定 2，读超时 10 秒
- 外层包装 SELECT * FROM (原SQL) AS _v LIMIT N —— **原 SQL 文本不修改**
- 最多取 2000 行用于计数（PRD F-04：行数 >2000 显示 2000+），预览只取前 10 行
- 返回的预览数据必须能 JSON 序列化（Decimal/日期在这里统一转换）
"""

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from app.core.db import ro_engine

logger = logging.getLogger(__name__)

# 计数上限：最多取 2001 行（多取 1 行用来判断"超过 2000"）
MAX_ROWS = 2000
# 预览行数
PREVIEW_ROWS = 10


@dataclass
class ExecResult:
    """一次试跑的结果。"""

    ok: bool
    error: str | None = None
    columns: list[str] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)
    row_count: int = 0
    # 是否因为超过 2000 行而截断（前端可显示 "2000+"）
    row_count_capped: bool = False
    elapsed_ms: int = 0


def build_wrapped_sql(sql: str, limit: int = MAX_ROWS) -> str:
    """生成用于执行的包装 SQL。

    注意：只用于执行，返回给前端的仍是原 SQL。
    末尾的分号要去掉，否则子查询语法会报错。
    """
    body = sql.strip().rstrip(";").strip()
    return f"SELECT * FROM (\n{body}\n) AS _v LIMIT {limit + 1}"


def verify(sql: str, ds_id: int | None = None) -> ExecResult:
    """在业务只读库上试跑 SQL（ds_id 为空时用默认业务库，M7 多知识库用各自连接）。"""
    started = time.perf_counter()
    wrapped = build_wrapped_sql(sql)

    try:
        columns, raw_rows = _fetch(wrapped, ds_id=ds_id)
    except Exception as exc:  # noqa: BLE001 - 数据库报错要变成可回灌的错误文本
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        message = _extract_db_error(exc)
        logger.warning("试跑失败（%s ms）：%s", elapsed_ms, message)
        return ExecResult(ok=False, error=message, elapsed_ms=elapsed_ms)

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    capped = len(raw_rows) > MAX_ROWS
    kept_rows = raw_rows[:MAX_ROWS]
    preview = [_jsonable_row(row) for row in kept_rows[:PREVIEW_ROWS]]

    logger.info(
        "试跑成功（%s ms）：返回 %s 行%s，列 %s",
        elapsed_ms,
        len(kept_rows),
        "（已截断）" if capped else "",
        columns,
    )
    return ExecResult(
        ok=True,
        error=None,
        columns=columns,
        rows=preview,
        row_count=len(kept_rows),
        row_count_capped=capped,
        elapsed_ms=elapsed_ms,
    )


def explain(sql: str, ds_id: int | None = None) -> ExecResult:
    """只执行 EXPLAIN（SCHEMA 档位）：验证表/字段/语法存在，**不执行、不返回数据**。

    用于"只建了结构库、没有数据"的场景（docs/17 §5 方案 C）。
    返回 ExecResult.ok=True 表示结构校验通过；rows/columns 恒为空。
    """
    started = time.perf_counter()
    body = sql.strip().rstrip(";").strip()
    statement = f"EXPLAIN {body}"

    try:
        _fetch(statement, max_rows=100, ds_id=ds_id)
    except Exception as exc:  # noqa: BLE001 - 数据库报错要变成可回灌的错误文本
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        message = _extract_db_error(exc)
        logger.warning("结构校验失败（%s ms）：%s", elapsed_ms, message)
        return ExecResult(ok=False, error=message, elapsed_ms=elapsed_ms)

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    logger.info("结构校验通过（%s ms，仅 EXPLAIN，未执行）", elapsed_ms)
    return ExecResult(ok=True, error=None, elapsed_ms=elapsed_ms)


def _fetch(
    sql: str, max_rows: int = MAX_ROWS, ds_id: int | None = None
) -> tuple[list[str], list[tuple]]:
    """用底层 DBAPI 游标执行 SQL，返回 (列名, 原始行)。

    为什么不用 SQLAlchemy 的 exec_driver_sql：
    它会把空参数元组传给 PyMySQL，PyMySQL 会做 Python 的 `sql % args` 格式化。
    生成的 SQL 里若有日期格式串（如 DATE_FORMAT(x, '%Y%m')），就会报
    "unsupported format character 'Y'"。传 args=None 的底层游标没有这个问题。

    ds_id 为空 → 用全局只读引擎（默认业务库）；否则按数据源建临时引擎（M7 多知识库）。
    """
    engine = None
    dispose = False
    if ds_id is None:
        engine = ro_engine
    else:
        from app.services import datasource_service

        datasource = datasource_service.get_datasource(ds_id)
        engine = datasource_service.create_business_engine(datasource)
        dispose = True

    connection = engine.raw_connection()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(sql)  # 不传 args，避免 % 被 Python 当格式化符
            columns = [item[0] for item in (cursor.description or [])]
            rows = cursor.fetchmany(max_rows + 1)
        finally:
            cursor.close()
    finally:
        connection.close()
        if dispose:
            engine.dispose()
    return columns, list(rows)


def check_read_only() -> None:
    """启动自检：业务库账号是否真的只有读权限（只告警，不阻断）。"""
    try:
        with ro_engine.connect() as connection:
            rows = connection.exec_driver_sql("SHOW GRANTS FOR CURRENT_USER()").fetchall()
    except Exception as exc:  # noqa: BLE001
        logger.warning("业务库只读自检失败（连接不可用）：%s", exc)
        return

    grants = " ".join(str(row[0]) for row in rows).upper()
    dangerous = [
        keyword
        for keyword in ("INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "ALL PRIVILEGES")
        if keyword in grants
    ]
    if dangerous:
        logger.warning(
            "业务库账号包含写权限（%s）！系统只靠 SQL 校验保证只读，请尽快换成只读账号",
            "、".join(dangerous),
        )
    else:
        logger.info("业务库只读自检通过：账号只有 SELECT 权限")


def _extract_db_error(exc: Exception) -> str:
    """从 SQLAlchemy 异常里抽出可读的 MySQL 报错。"""
    original = getattr(exc, "orig", None)
    message = str(original) if original is not None else str(exc)
    message = re.sub(r"\s+", " ", message).strip()
    return message[:500] or "未知数据库错误"


def _jsonable_row(row: Any) -> list:
    """把一行数据转成可 JSON 序列化的 list。"""
    values = list(row)
    return [_jsonable_value(value) for value in values]


def _jsonable_value(value: Any) -> Any:
    """单个值转 JSON 安全类型（Decimal 转 float、日期转字符串）。"""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, timedelta):
        return str(value)
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", errors="replace")
    return str(value)
