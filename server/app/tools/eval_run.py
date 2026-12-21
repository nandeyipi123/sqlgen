"""离线评测脚本：跑评测集 jsonl，产出准确率报告。

用法（在 server/ 目录执行）：

    uv run python -m app.tools.eval_run                 # 旧评测集（30 条），输出 server/docs/07-评测报告.md
    uv run python -m app.tools.eval_run --limit 5       # 先跑 5 条试水
    uv run python -m app.tools.eval_run --difficulty EASY

    # M33-O11-B：跨案例盲测评测集（epmp 结构库 ds_id=2，SCHEMA 档位 → EXECUTE=EXPLAIN）
    uv run python -m app.tools.eval_run --file ../seed/eval-questions-epmp-blind.jsonl \
        --ds-id 2 --keep-mode --output ../docs/27-epmp盲测评测报告.md \
        --save-json docs/.eval-blind-baseline.json --label "blind-baseline"

说明：
- 逐条跑完整流水线（真实调大模型 + 只读试跑/结构校验），但 **不写 t_chat_message**，不会污染用户历史
- 会自动判定：可执行 / 表命中 / 字段命中 / 片段命中（旧口径）+ M33-O11-B 新维度：
  输出列完整（expectColumns）、组织编号过滤（expectOrgNos）、反模式零触发（forbidPatterns）、
  关联表命中（expectJoinTables）；并按 EASY/MEDIUM/HARD 分层统计
- 旧评测集（没有 expectColumns/expectOrgNos/forbidPatterns/expectJoinTables）100% 兼容：
  新维度视为"未配置→跳过"，`correct / first_pass` 口径与旧版一致
- 试跑档位：默认仍**进程内锁定 AUTO**（兼容旧行为）；`--keep-mode` 时不覆写，
  沿用知识库当前档位（例如 epmp 库级 SCHEMA → 只 EXPLAIN → execStatus=SCHEMA_OK，也算可执行）
- 会真实消耗 token（30 条约 6~10 万 tokens，成本约 0.2~0.5 元）
"""

import argparse
import json
import logging
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import sqlglot
from sqlalchemy import func, select
from sqlglot import exp

from app.core import app_config
from app.core.config import settings
from app.core.db import PlatformSession
from app.core.time_utils import now_shanghai
from app.models import LlmCallLog
from app.services import orchestrator
from app.services.schema_context import schema_context

logger = logging.getLogger(__name__)

# server/app/tools/eval_run.py -> 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FILE = PROJECT_ROOT / "seed" / "eval-questions.jsonl"
SERVER_DIR = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = SERVER_DIR / "docs" / "07-评测报告.md"

LEVELS = ("EASY", "MEDIUM", "HARD")

# 视为"可执行/结构校验通过"的 execStatus（M33-O11-B：SCHEMA 档位 EXPLAIN 通过 → SCHEMA_OK）
EXECUTABLE_STATUSES = ("OK", "SCHEMA_OK")

# 默认评测档位说明（旧行为：进程内锁定 AUTO）
AUTO_LOCK_MODE_TEXT = "AUTO（评测期间进程内锁定，不受前台/管理端改档位影响）"

# 正则兜底：SQL 解析失败时用它找 NULL AS 占位
_NULL_AS_FALLBACK = re.compile(r"\bnull\s+as\b", flags=re.I)


@dataclass
class QuestionResult:
    """一道题的评测结果。"""

    id: int
    question: str
    difficulty: str
    exec_status: str | None = None
    repair_rounds: int = 0
    sql: str = ""
    tables: list[str] = field(default_factory=list)
    elapsed_ms: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost: float = 0.0
    executable: bool = False
    table_hit: bool = False
    field_hit: bool = False
    contain_hit: bool = False
    error: str | None = None

    # ---------- M33-O11-B 新增（全部带默认值，旧数据/旧用法不受影响） ----------
    # 评测集可选字段
    category: str | None = None
    expect_tables: list[str] = field(default_factory=list)
    expect_fields: list[str] = field(default_factory=list)
    must_contain: list[str] = field(default_factory=list)
    expect_columns: list[str] = field(default_factory=list)
    expect_org_nos: list[str] = field(default_factory=list)
    forbid_patterns: list[str] = field(default_factory=list)
    expect_join_tables: list[str] = field(default_factory=list)
    # 旧维度缺失明细（§4 定位用）
    missing_tables: list[str] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    # 新维度判定（未配置对应字段 → 视为跳过，恒 True）
    output_columns: list[str] = field(default_factory=list)
    column_hit: bool = True
    column_coverage: float | None = None
    missing_columns: list[str] = field(default_factory=list)
    org_hit: bool = True
    missing_org_nos: list[str] = field(default_factory=list)
    forbid_hits: list[str] = field(default_factory=list)
    antipattern_ok: bool = True
    join_hit: bool = True
    missing_join_tables: list[str] = field(default_factory=list)
    null_placeholder: bool = False

    @property
    def correct(self) -> bool:
        """自动判定为"正确"（修复后成功）。

        = 可执行 + 表/字段/片段命中 + expectColumns 全覆盖 + expectOrgNos 命中
          + 无 forbidPatterns 命中 + expectJoinTables 命中（未配置的维度跳过）。
        旧评测集没有新增 4 个字段 → 新维度恒 True → 口径与旧版完全一致。
        `NULL AS` 占位只统计、不判错（缺列时鼓励诚实占位，不胡编字段）。
        """
        return (
            self.executable
            and self.table_hit
            and self.field_hit
            and self.contain_hit
            and self.column_hit
            and self.org_hit
            and self.antipattern_ok
            and self.join_hit
        )

    @property
    def first_pass(self) -> bool:
        """一次成功：没有触发修复且自动判定正确。"""
        return self.correct and self.repair_rounds == 0

    def failed_dimensions(self) -> list[str]:
        """未通过的判定维度（中文名，供 §4 明细/测试断言）。"""
        dimensions: list[str] = []
        if not self.executable:
            dimensions.append("可执行")
        if not self.table_hit:
            dimensions.append("表")
        if not self.field_hit:
            dimensions.append("字段")
        if not self.contain_hit:
            dimensions.append("片段")
        if not self.column_hit:
            dimensions.append("输出列")
        if not self.org_hit:
            dimensions.append("组织编号")
        if not self.antipattern_ok:
            dimensions.append("反模式")
        if not self.join_hit:
            dimensions.append("关联表")
        return dimensions


# ---------- 评测集 ----------
def load_questions(
    file_path: Path, limit: int | None = None, difficulty: str | None = None
) -> list[dict]:
    """读 jsonl 评测集（旧字段/新字段都支持；未知字段原样保留）。"""
    if not file_path.exists():
        raise SystemExit(f"找不到评测集：{file_path}")
    questions = []
    for line in file_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        questions.append(json.loads(line))
    if difficulty:
        level = difficulty.upper()
        if level not in LEVELS:
            raise SystemExit(f"--difficulty 只能是 {'/'.join(LEVELS)}")
        questions = [item for item in questions if item.get("difficulty") == level]
    if limit:
        questions = questions[:limit]
    return questions


# ---------- 单条评测 ----------
def _last_log_id() -> int:
    with PlatformSession() as db:
        return int(db.execute(select(func.max(LlmCallLog.id))).scalar_one() or 0)


def _collect_usage(min_id: int) -> tuple[int, int, float]:
    """统计本次问题新产生的 token 与费用。

    只统计 session_id 为空的调用（评测不建会话），避免把同时有人在网页上
    提问产生的调用算进来。
    """
    with PlatformSession() as db:
        rows = db.scalars(
            select(LlmCallLog).where(
                LlmCallLog.id > min_id,
                LlmCallLog.session_id.is_(None),
            )
        ).all()
    prompt = sum(row.prompt_tokens or 0 for row in rows)
    completion = sum(row.completion_tokens or 0 for row in rows)
    cost = sum(float(row.cost or 0) for row in rows)
    return prompt, completion, cost


# ---------- 判定纯函数（M33-O11-B：全部可单测，不依赖 DB/LLM） ----------
def _as_str_list(value) -> list[str]:
    """把 JSONL 可选列表字段规整为字符串列表。

    None/缺省 → []；单个字符串 → [字符串]；列表 → 逐项转字符串（跳过 None/空串）。
    非空字符串保留原始空白（forbidPatterns 的正则里空格有意义）。
    """
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, (list, tuple, set)):
        return [str(item) for item in value if item is not None and str(item).strip()]
    return []


def _missing_fields(sql: str, expect_fields: list[str]) -> list[str]:
    """未在 SQL 文本里出现的期望字段（支持 表.字段 写法；旧版字段命中口径不变）。"""
    lowered = (sql or "").lower()
    missing: list[str] = []
    for item in expect_fields or []:
        text = str(item)
        if "." in text:
            table, column = text.split(".", 1)
            ok = table.lower() in lowered and bool(
                re.search(r"\b" + re.escape(column) + r"\b", sql or "", flags=re.I)
            )
        else:
            ok = bool(re.search(r"\b" + re.escape(text) + r"\b", sql or "", flags=re.I))
        if not ok:
            missing.append(text)
    return missing


def _field_hit(sql: str, expect_fields: list[str]) -> bool:
    """字段命中：SQL 文本里出现全部期望字段（支持 表.字段 写法）。"""
    return not _missing_fields(sql, expect_fields)


def _contain_hit(sql: str, must_contain: list[str]) -> bool:
    lowered = (sql or "").lower()
    return all(str(fragment).lower() in lowered for fragment in (must_contain or []))


def _normalize_column(text) -> str:
    """列名/别名归一化：去空白与常见标点、引号、反引号、括号，转小写。"""
    cleaned = re.sub(r"[\s`'\"“”‘’（）()【】\[\]，,。.:：、;；/\\|]+", "", str(text or ""))
    return cleaned.lower()


def _projection_name(projection) -> str:
    """单个 SELECT 投影的输出名：显式别名优先 → 裸列名 → 表达式原文。"""
    if isinstance(projection, exp.Alias):
        return str(projection.alias or "")
    name = projection.alias_or_name
    if name:
        return str(name)
    return projection.sql(dialect="mysql")


def _extract_output_columns(sql: str) -> list[str]:
    """取 SQL **最外层 SELECT** 的输出列名（别名优先，其次裸列名，再退表达式原文）。

    - `SELECT a.cons_no AS 客户编号, COUNT(*) AS 笔数 ...` → ["客户编号", "笔数"]
    - `SELECT a.cons_no 客户编号 ...`（省略 AS）→ ["客户编号"]
    - CTE / 子查询：只取最外层 SELECT（`tree.find(exp.Select)` 先命中最外层）
    - UNION：取第一个分支（MySQL 结果列名以第一个 SELECT 为准）
    - 解析失败 / 无 SELECT / SELECT * → []（新指标会据此判缺列；旧数据集不受影响）
    """
    text = (sql or "").strip()
    if not text:
        return []
    try:
        tree = sqlglot.parse_one(text, dialect="mysql")
    except Exception:  # noqa: BLE001 - 解析失败按"取不到输出列"处理
        return []
    if tree is None:
        return []
    select_expr = tree.find(exp.Select)
    if select_expr is None:
        return []
    return [
        name
        for name in (_projection_name(projection) for projection in select_expr.expressions)
        if name
    ]


def _column_coverage(
    output_columns: list[str], expect_columns: list[str]
) -> tuple[bool, list[str], float | None]:
    """输出列覆盖判定 → (是否全覆盖, 缺失的期望列, 覆盖率 0~1)。

    - 未配置 expectColumns → (True, [], None)（跳过该维度）
    - 命中口径：归一化后完全相等；或输出别名包含期望别名（如期望"实收电费"、
      输出"实收电费(元)"；避免"应收电费"与"实收电费"这类语义不同的误命中）
    """
    if not expect_columns:
        return True, [], None
    normalized = [_normalize_column(name) for name in (output_columns or [])]
    normalized = [name for name in normalized if name]
    missing: list[str] = []
    hit = 0
    total = 0
    for expected in expect_columns:
        target = _normalize_column(expected)
        if not target:
            continue
        total += 1
        matched = any(
            out == target or (len(target) >= 2 and target in out) for out in normalized
        )
        if matched:
            hit += 1
        else:
            missing.append(expected)
    if not total:
        return True, [], None
    return (not missing), missing, round(hit / total, 4)


def _check_org_nos(sql: str, expect_org_nos: list[str]) -> tuple[bool, list[str]]:
    """组织编号过滤命中：SQL 文本是否包含全部期望编号（`'5100120'` / `5100120` 都算）。

    未配置 expectOrgNos → (True, [])（跳过该维度）。
    """
    if not expect_org_nos:
        return True, []
    text = sql or ""
    missing: list[str] = []
    for org in expect_org_nos:
        number = str(org).strip()
        if not number:
            continue
        if number not in text:
            missing.append(str(org))
    return (not missing), missing


def _find_forbid_hits(sql: str, forbid_patterns: list[str]) -> list[str]:
    """返回 SQL 命中的反模式（原始 pattern 字符串）；未命中 → []。

    - 正则匹配大小写不敏感（`ac_org\\.name\\s+like` 也能命中 `ac_org.name LIKE`）
    - 非法正则降级为子串匹配并记 warning（不因评测集笔误中断整批评测）
    - 未配置 → []
    """
    text = sql or ""
    hits: list[str] = []
    for pattern in forbid_patterns or []:
        raw = str(pattern)
        if not raw.strip():
            continue
        try:
            matched = re.search(raw, text, flags=re.I) is not None
        except re.error:
            logger.warning("forbidPatterns 正则非法，降级为子串匹配：%r", raw)
            matched = raw.lower() in text.lower()
        if matched:
            hits.append(raw)
    return hits


def _check_join_tables(
    actual_tables, expect_join_tables: list[str]
) -> tuple[bool, list[str]]:
    """关联表命中：实际用到的表 ⊇ expectJoinTables（大小写不敏感）；未配置 → 跳过。"""
    if not expect_join_tables:
        return True, []
    actual = {str(table).lower() for table in (actual_tables or [])}
    missing = [
        str(table)
        for table in expect_join_tables
        if str(table).strip() and str(table).lower() not in actual
    ]
    return (not missing), missing


def _has_null_placeholder(sql: str) -> bool:
    """是否含 `NULL AS <别名>` 占位输出列。

    用 sqlglot 判定 `Alias(this=Null)`，因此 `CAST(NULL AS CHAR) AS x` 不算占位；
    解析失败时退回正则 `\\bnull\\s+as\\b`。
    """
    text = (sql or "").strip()
    if not text:
        return False
    try:
        tree = sqlglot.parse_one(text, dialect="mysql")
    except Exception:  # noqa: BLE001 - 解析失败走正则兜底
        return bool(_NULL_AS_FALLBACK.search(text))
    if tree is None:
        return bool(_NULL_AS_FALLBACK.search(text))
    for select_expr in tree.find_all(exp.Select):
        for projection in select_expr.expressions:
            if isinstance(projection, exp.Alias) and isinstance(projection.this, exp.Null):
                return True
    return False


def judge(
    item: dict,
    *,
    sql: str = "",
    tables: list[str] | None = None,
    exec_status: str | None = None,
    repair_rounds: int = 0,
    error: str | None = None,
) -> QuestionResult:
    """纯判定函数：给定题目 JSON + 生成的 SQL/表/执行状态 → 计算全部命中维度。

    `evaluate_one` 跑完流水线后调用它；单元测试可脱离 LLM/DB 直接构造场景。
    """
    expect_tables = _as_str_list(item.get("expectTables"))
    expect_fields = _as_str_list(item.get("expectFields"))
    must_contain = _as_str_list(item.get("mustContain"))
    expect_columns = _as_str_list(item.get("expectColumns"))
    expect_org_nos = _as_str_list(item.get("expectOrgNos"))
    forbid_patterns = _as_str_list(item.get("forbidPatterns"))
    expect_join_tables = _as_str_list(item.get("expectJoinTables"))
    category_value = item.get("category")
    category = str(category_value) if category_value not in (None, "") else None

    result = QuestionResult(
        id=int(item.get("id") or 0),
        question=str(item.get("question") or ""),
        difficulty=str(item.get("difficulty") or "EASY").upper(),
        category=category,
        exec_status=exec_status,
        repair_rounds=int(repair_rounds or 0),
        sql=sql or "",
        tables=[str(table) for table in (tables or [])],
        error=error,
        expect_tables=expect_tables,
        expect_fields=expect_fields,
        must_contain=must_contain,
        expect_columns=expect_columns,
        expect_org_nos=expect_org_nos,
        forbid_patterns=forbid_patterns,
        expect_join_tables=expect_join_tables,
    )
    actual_tables = {table.lower() for table in result.tables}

    # 旧维度（口径保持不变；executable 新增兼容 SCHEMA_OK）
    result.executable = exec_status in EXECUTABLE_STATUSES
    result.missing_tables = [
        table for table in expect_tables if table.lower() not in actual_tables
    ]
    result.table_hit = not result.missing_tables
    result.missing_fields = _missing_fields(result.sql, expect_fields)
    result.field_hit = not result.missing_fields
    result.contain_hit = _contain_hit(result.sql, must_contain)

    # M33-O11-B 新维度
    result.output_columns = _extract_output_columns(result.sql)
    (
        result.column_hit,
        result.missing_columns,
        result.column_coverage,
    ) = _column_coverage(result.output_columns, expect_columns)
    result.org_hit, result.missing_org_nos = _check_org_nos(result.sql, expect_org_nos)
    result.forbid_hits = _find_forbid_hits(result.sql, forbid_patterns)
    result.antipattern_ok = not result.forbid_hits
    result.join_hit, result.missing_join_tables = _check_join_tables(
        actual_tables, expect_join_tables
    )
    result.null_placeholder = _has_null_placeholder(result.sql)
    return result


def evaluate_one(item: dict, operator: str, ds_id: int | None = None) -> QuestionResult:
    """跑一道题并判定。ds_id 为空用默认知识库；多知识库评测传对应 ds。"""
    log_id_before = _last_log_id()
    started = time.perf_counter()

    message = None
    error_event = None
    try:
        for event in orchestrator.run(
            None, str(item.get("question") or ""), operator, persist=False, ds_id=ds_id
        ):
            if event.event == "result":
                message = event.data.get("message")
            elif event.event == "error":
                error_event = event.data
    except Exception as exc:  # noqa: BLE001 - 单条异常不影响整批评测
        error_event = {"msg": f"评测异常：{exc}"}

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    prompt_tokens, completion_tokens, cost = _collect_usage(log_id_before)

    if message is None:
        result = judge(
            item,
            sql="",
            tables=[],
            exec_status=None,
            repair_rounds=0,
            error=(error_event or {}).get("msg") or "没有返回结果",
        )
    else:
        result = judge(
            item,
            sql=str(message.get("sql") or ""),
            tables=[str(table) for table in (message.get("tables") or [])],
            exec_status=message.get("execStatus"),
            repair_rounds=int(message.get("repairRounds") or 0),
            error=message.get("execError"),
        )

    result.elapsed_ms = elapsed_ms
    result.prompt_tokens = prompt_tokens
    result.completion_tokens = completion_tokens
    result.cost = cost
    return result


# ---------- 统计 ----------
def _rate(part: int, total: int) -> str:
    return f"{part / total * 100:.1f}%" if total else "-"


def _pct(part: int, total: int) -> float | None:
    """百分数（0~100，1 位小数）；分母为 0 返回 None（该维度未配置/无样本）。"""
    return round(part / total * 100, 1) if total else None


def _group_stats(results: list[QuestionResult]) -> dict:
    """汇总一组结果。旧键全部保留（与旧版逐字段一致），新指标为 additive。"""
    total = len(results)
    # 新维度只在"配置了对应字段"的题目里统计，避免未配置的题把分母拉大
    column_results = [item for item in results if item.expect_columns]
    org_results = [item for item in results if item.expect_org_nos]
    forbid_results = [item for item in results if item.forbid_patterns]
    join_results = [item for item in results if item.expect_join_tables]

    column_hit = sum(1 for item in column_results if item.column_hit)
    org_hit = sum(1 for item in org_results if item.org_hit)
    antipattern_clean = sum(1 for item in forbid_results if item.antipattern_ok)
    join_hit = sum(1 for item in join_results if item.join_hit)
    coverages = [
        item.column_coverage
        for item in column_results
        if item.column_coverage is not None
    ]

    return {
        # ---- 旧指标（名称/类型/口径全不变） ----
        "total": total,
        "first_pass": sum(1 for item in results if item.first_pass),
        "correct": sum(1 for item in results if item.correct),
        "executable": sum(1 for item in results if item.executable),
        "table_hit": sum(1 for item in results if item.table_hit),
        "field_hit": sum(1 for item in results if item.field_hit),
        "contain_hit": sum(1 for item in results if item.contain_hit),
        "avg_elapsed_ms": int(sum(item.elapsed_ms for item in results) / total) if total else 0,
        "avg_tokens": int(
            sum(item.prompt_tokens + item.completion_tokens for item in results) / total
        )
        if total
        else 0,
        "total_cost": sum(item.cost for item in results),
        "prompt_tokens": sum(item.prompt_tokens for item in results),
        "completion_tokens": sum(item.completion_tokens for item in results),
        # ---- M33-O11-B 新指标（分母=配置了对应字段的题数；无样本为 None） ----
        "avg_prompt_tokens": int(
            sum(item.prompt_tokens for item in results) / total
        )
        if total
        else 0,
        "avg_completion_tokens": int(
            sum(item.completion_tokens for item in results) / total
        )
        if total
        else 0,
        "column_expected": len(column_results),
        "column_hit": column_hit,
        "column_coverage_rate": _pct(column_hit, len(column_results)),
        "column_avg_coverage": round(sum(coverages) / len(coverages) * 100, 1)
        if coverages
        else None,
        "org_expected": len(org_results),
        "org_hit": org_hit,
        "org_filter_rate": _pct(org_hit, len(org_results)),
        "antipattern_expected": len(forbid_results),
        "antipattern_clean": antipattern_clean,
        "no_antipattern_rate": _pct(antipattern_clean, len(forbid_results)),
        "join_expected": len(join_results),
        "join_hit": join_hit,
        "join_table_hit_rate": _pct(join_hit, len(join_results)),
        "null_placeholder_count": sum(1 for item in results if item.null_placeholder),
    }


# ---------- 对比与导出 ----------
def _summary_json(
    results: list[QuestionResult],
    source_file: Path,
    label: str,
    mode_text: str | None = None,
) -> dict:
    """把本次评测汇总成可对比的 JSON（供下一次 --compare 用）。

    M33-O11-B：overall/levels 带新指标；results 逐条带新维度明细（全部 additive）。
    """
    return {
        "label": label,
        "generatedAt": now_shanghai().strftime("%Y-%m-%d %H:%M:%S"),
        "sourceFile": source_file.name,
        "mode": mode_text,
        "overall": _group_stats(results),
        "levels": {
            level: _group_stats([item for item in results if item.difficulty == level])
            for level in LEVELS
        },
        # 逐条明细（含 SQL），方便对比两版生成的差异 / 验证 LIMIT 之类细节
        "results": [
            {
                # 旧字段
                "id": item.id,
                "difficulty": item.difficulty,
                "question": item.question,
                "execStatus": item.exec_status,
                "repairRounds": item.repair_rounds,
                "sql": item.sql,
                "tables": item.tables,
                "firstPass": item.first_pass,
                "correct": item.correct,
                # M33-O11-B 新字段
                "category": item.category,
                "executable": item.executable,
                "tableHit": item.table_hit,
                "fieldHit": item.field_hit,
                "containHit": item.contain_hit,
                "missingTables": item.missing_tables,
                "missingFields": item.missing_fields,
                "outputColumns": item.output_columns,
                "columnHit": item.column_hit,
                "columnCoverage": item.column_coverage,
                "missingColumns": item.missing_columns,
                "orgHit": item.org_hit,
                "missingOrgNos": item.missing_org_nos,
                "antipatternOk": item.antipattern_ok,
                "forbidHits": item.forbid_hits,
                "joinHit": item.join_hit,
                "missingJoinTables": item.missing_join_tables,
                "nullPlaceholder": item.null_placeholder,
                "promptTokens": item.prompt_tokens,
                "completionTokens": item.completion_tokens,
                "elapsedMs": item.elapsed_ms,
                "error": item.error,
            }
            for item in results
        ],
    }


def _format_metric(value, kind: str) -> str:
    """对比表里的数值格式化（None → —）。"""
    if value is None:
        return "—"
    if kind in ("pct", "pct_opt"):
        return f"{value:.1f}%"
    if kind in ("int", "int_opt"):
        return f"{value:.0f}"
    if kind == "ms":
        return f"{value:.0f} ms"
    return f"{value:.6f} 元"


def _delta_text(delta: float, kind: str) -> str:
    if kind in ("pct", "pct_opt"):
        return f"{delta:+.1f} 个百分点"
    if kind in ("int", "int_opt"):
        return f"{delta:+.0f}"
    if kind == "ms":
        return f"{delta:+.0f} ms"
    return f"{delta:+.6f} 元"


def _comparison_section(baseline: dict, current: dict) -> list[str]:
    """生成上一版 vs 本次对比表（兼容旧基线 JSON：缺失的新指标显示 —）。"""
    base = baseline.get("overall", {}) or {}
    cur = current.get("overall", {}) or {}

    def rate(stats: dict, key: str) -> float:
        return (stats.get(key, 0) or 0) / (stats.get("total") or 1) * 100

    def avg_prompt_tokens(stats: dict) -> float | None:
        if stats.get("avg_prompt_tokens") is not None:
            return stats.get("avg_prompt_tokens")
        total = stats.get("total") or 0
        if total and stats.get("prompt_tokens") is not None:
            return (stats.get("prompt_tokens") or 0) / total
        return None

    def derived_rate(stats: dict, rate_key: str, expected_key: str, hit_key: str):
        """优先读新指标；旧基线只有计数时按计数现算；都没有 → None。"""
        if stats.get(rate_key) is not None:
            return stats.get(rate_key)
        expected = stats.get(expected_key) or 0
        if expected:
            return (stats.get(hit_key) or 0) / expected * 100
        return None

    # 旧指标行（格式/口径与旧版一致）
    rows: list[tuple[str, object, object, str]] = [
        ("一次成功率", rate(base, "first_pass"), rate(cur, "first_pass"), "pct"),
        ("修复后成功率", rate(base, "correct"), rate(cur, "correct"), "pct"),
        ("可执行率", rate(base, "executable"), rate(cur, "executable"), "pct"),
        ("表命中率", rate(base, "table_hit"), rate(cur, "table_hit"), "pct"),
        ("字段命中率", rate(base, "field_hit"), rate(cur, "field_hit"), "pct"),
        ("片段命中率", rate(base, "contain_hit"), rate(cur, "contain_hit"), "pct"),
        ("平均耗时", base.get("avg_elapsed_ms", 0), cur.get("avg_elapsed_ms", 0), "ms"),
        ("平均 tokens", base.get("avg_tokens", 0), cur.get("avg_tokens", 0), "int"),
        ("成本合计", base.get("total_cost", 0), cur.get("total_cost", 0), "money"),
    ]

    # M33-O11-B 新指标行：两版都没配置的维度不展示；只有一边有 → 另一边显示 —
    new_rows: list[tuple[str, object, object, str]] = [
        (
            "输出列完整率",
            derived_rate(base, "column_coverage_rate", "column_expected", "column_hit"),
            derived_rate(cur, "column_coverage_rate", "column_expected", "column_hit"),
            "pct_opt",
        ),
        (
            "平均列覆盖",
            base.get("column_avg_coverage"),
            cur.get("column_avg_coverage"),
            "pct_opt",
        ),
        (
            "组织编号过滤命中率",
            derived_rate(base, "org_filter_rate", "org_expected", "org_hit"),
            derived_rate(cur, "org_filter_rate", "org_expected", "org_hit"),
            "pct_opt",
        ),
        (
            "反模式零触发率",
            derived_rate(base, "no_antipattern_rate", "antipattern_expected", "antipattern_clean"),
            derived_rate(cur, "no_antipattern_rate", "antipattern_expected", "antipattern_clean"),
            "pct_opt",
        ),
        (
            "关联表命中率",
            derived_rate(base, "join_table_hit_rate", "join_expected", "join_hit"),
            derived_rate(cur, "join_table_hit_rate", "join_expected", "join_hit"),
            "pct_opt",
        ),
        (
            "NULL AS 占位题数",
            base.get("null_placeholder_count"),
            cur.get("null_placeholder_count"),
            "int_opt",
        ),
        ("平均 Prompt Tokens", avg_prompt_tokens(base), avg_prompt_tokens(cur), "int_opt"),
    ]
    for row in new_rows:
        if row[1] is None and row[2] is None:
            continue
        rows.append(row)

    lines = ["## 1.1 上一版 vs 本次对比", ""]
    lines.append(
        f"- 上一版：{baseline.get('label', '上一版')}（{baseline.get('generatedAt', '')}，"
        f"评测集 `{baseline.get('sourceFile', '')}`）"
    )
    lines.append(f"- 本次：{current.get('label', '本次')}（{current.get('generatedAt', '')}）")
    lines.append("")
    lines.append("| 指标 | 上一版 | 本次 | 变化 |")
    lines.append("|---|---|---|---|")
    for name, base_value, cur_value, kind in rows:
        base_text = _format_metric(base_value, kind)
        cur_text = _format_metric(cur_value, kind)
        if base_value is None or cur_value is None:
            delta_text = "—"
        else:
            delta_text = _delta_text(cur_value - base_value, kind)
        lines.append(f"| {name} | {base_text} | {cur_text} | {delta_text} |")
    lines.append("")
    if baseline.get("sourceFile") != current.get("sourceFile"):
        lines.append("> 注意：两版评测集文件不同，数字不完全可比。")
        lines.append("")
    return lines


# ---------- 报告 ----------
def _dim_mark(expect, hit: bool) -> str:
    """新维度在 §3 的标记：未配置 → —；配置了 → ✅/❌。"""
    if not expect:
        return "—"
    return "✅" if hit else "❌"


def _coverage_cell(stats: dict) -> str:
    """§1「输出列完整率」单元格（含平均列覆盖）。"""
    if stats.get("column_coverage_rate") is None:
        return "-（本评测集未配置 expectColumns）"
    text = f"{stats['column_coverage_rate']:.1f}%（{stats['column_hit']}/{stats['column_expected']} 题）"
    if stats.get("column_avg_coverage") is not None:
        text += f"，平均列覆盖 {stats['column_avg_coverage']:.1f}%"
    return text


def _configured_rate_cell(
    stats: dict, rate_key: str, hit_key: str, expected_key: str, config_name: str
) -> str:
    """§1 新指标单元格：未配置该字段 → 说明；否则 百分比（命中/配置数）。"""
    rate_value = stats.get(rate_key)
    if rate_value is None:
        return f"-（本评测集未配置 {config_name}）"
    return f"{rate_value:.1f}%（{stats.get(hit_key, 0)}/{stats.get(expected_key, 0)} 题）"


def build_report(
    results: list[QuestionResult],
    source_file: Path,
    baseline: dict | None = None,
    mode_text: str | None = None,
) -> str:
    """生成 Markdown 报告（旧结构保留，新增 M33-O11-B 指标与失败维度明细）。"""
    generated_at = now_shanghai().strftime("%Y-%m-%d %H:%M:%S")
    # 默认沿用旧行为：评测期间进程内锁定 AUTO；--keep-mode 时传入真实档位说明
    mode_text = mode_text or AUTO_LOCK_MODE_TEXT
    overall = _group_stats(results)
    by_level = {
        level: _group_stats([item for item in results if item.difficulty == level])
        for level in LEVELS
    }
    models = _model_names(results)
    level_labels = {"EASY": "EASY", "MEDIUM": "MEDIUM", "HARD": "HARD"}

    has_new_dims = any(
        item.expect_columns
        or item.expect_org_nos
        or item.forbid_patterns
        or item.expect_join_tables
        for item in results
    )
    show_category = any(item.category for item in results)
    placeholder_ids = [item.id for item in results if item.null_placeholder]

    lines: list[str] = []
    lines.append("# 07 · 评测报告（自动生成）")
    lines.append("")
    lines.append(f"- 生成时间：{generated_at}")
    lines.append(f"- 评测集：`{source_file.name}`，共 **{overall['total']}** 条")
    lines.append(f"- 试跑档位：`{mode_text}`")
    lines.append(f"- 大模型：请求 `{settings.llm_model}`，实际返回 {models or '未知'}")
    lines.append("")
    lines.append("**自动判定口径**（人工口径正确率需另看）：")
    lines.append("")
    lines.append("- 可执行 = `execStatus in (OK, SCHEMA_OK)`（SCHEMA 档位 EXPLAIN 通过 → `SCHEMA_OK` 也算可执行）")
    lines.append("- 表命中 = SQL 实际用到的表包含 `expectTables` 全部表")
    lines.append("- 字段命中 = SQL 文本包含 `expectFields` 全部字段")
    lines.append("- 片段命中 = SQL 文本包含 `mustContain` 全部片段")
    lines.append("- 输出列完整 = 最外层 SELECT 输出列/别名包含 `expectColumns` 全部（未配置该字段的题目跳过）")
    lines.append("- 组织编号命中 = SQL 文本包含 `expectOrgNos` 全部编号（未配置则跳过）")
    lines.append("- 反模式零触发 = SQL 不命中 `forbidPatterns` 任一正则（未配置则跳过）")
    lines.append("- 关联表命中 = SQL 实际用到的表包含 `expectJoinTables` 全部（未配置则跳过）")
    lines.append("- **一次成功** = 以上全满足且 `repairRounds == 0`")
    lines.append("- **修复后成功** = 以上全满足（允许经过自动修复）")
    lines.append("- `NULL AS` 占位只统计题数、不判错（缺列时鼓励诚实输出 `NULL AS`，不胡编字段）")
    lines.append("")
    lines.append("## 1. 总览")
    lines.append("")
    lines.append("| 指标 | 数值 |")
    lines.append("|---|---|")
    lines.append(f"| 一次成功率 | {_rate(overall['first_pass'], overall['total'])}（{overall['first_pass']}/{overall['total']}） |")
    lines.append(f"| 修复后成功率 | {_rate(overall['correct'], overall['total'])}（{overall['correct']}/{overall['total']}） |")
    lines.append(f"| 可执行率 | {_rate(overall['executable'], overall['total'])} |")
    lines.append(f"| 表命中率 | {_rate(overall['table_hit'], overall['total'])} |")
    lines.append(f"| 字段命中率 | {_rate(overall['field_hit'], overall['total'])} |")
    lines.append(f"| 片段命中率 | {_rate(overall['contain_hit'], overall['total'])} |")
    lines.append(f"| 输出列完整率（column_coverage_rate） | {_coverage_cell(overall)} |")
    lines.append(
        f"| 组织编号过滤命中率（org_filter_rate） | "
        f"{_configured_rate_cell(overall, 'org_filter_rate', 'org_hit', 'org_expected', 'expectOrgNos')} |"
    )
    lines.append(
        f"| 反模式零触发率（no_antipattern_rate） | "
        f"{_configured_rate_cell(overall, 'no_antipattern_rate', 'antipattern_clean', 'antipattern_expected', 'forbidPatterns')} |"
    )
    lines.append(
        f"| 关联表命中率（expectJoinTables） | "
        f"{_configured_rate_cell(overall, 'join_table_hit_rate', 'join_hit', 'join_expected', 'expectJoinTables')} |"
    )
    lines.append(f"| NULL AS 占位题数（null_placeholder_count） | {overall['null_placeholder_count']} 题 |")
    lines.append(f"| 平均耗时 | {overall['avg_elapsed_ms']} ms |")
    lines.append(f"| 平均 Prompt Tokens | {overall['avg_prompt_tokens']} |")
    lines.append(f"| 平均 tokens（输入+输出） | {overall['avg_tokens']} |")
    lines.append(f"| tokens 合计 | 输入 {overall['prompt_tokens']} / 输出 {overall['completion_tokens']} |")
    lines.append(f"| 成本合计（估算） | {overall['total_cost']:.6f} 元 |")
    lines.append("")
    if placeholder_ids:
        lines.append(
            f"- 含 `NULL AS` 占位的题目：{'、'.join(f'#{item_id}' for item_id in placeholder_ids)}"
            "（仅统计，不判错；缺列时是诚实占位）"
        )
        lines.append("")
    lines.append(
        "> 新指标口径：`*_rate` 为百分数（0~100）；分母是**配置了对应字段的题目数**（未配置的维度显示 `-`）；"
        "`column_avg_coverage` 为有 `expectColumns` 题目的平均列覆盖率。"
    )
    lines.append("")
    if baseline:
        current_summary = _summary_json(
            results,
            source_file,
            f"本次评测（{now_shanghai().strftime('%Y-%m-%d %H:%M')}）",
            mode_text=mode_text,
        )
        lines.extend(_comparison_section(baseline, current_summary))
    lines.append("## 2. 分层结果")
    lines.append("")
    level_headers = ["难度", "条数", "一次成功率", "修复后成功率", "可执行率", "表命中率", "字段命中率", "片段命中率"]
    if has_new_dims:
        level_headers += ["输出列完整率", "组织过滤", "反模式零触发", "关联表", "NULL AS"]
    level_headers += ["平均耗时", "平均 tokens"]
    lines.append("| " + " | ".join(level_headers) + " |")
    lines.append("|" + "---|" * len(level_headers))
    for level in LEVELS:
        stats = by_level[level]
        if not stats["total"]:
            continue
        cells = [
            level_labels[level],
            str(stats["total"]),
            _rate(stats["first_pass"], stats["total"]),
            _rate(stats["correct"], stats["total"]),
            _rate(stats["executable"], stats["total"]),
            _rate(stats["table_hit"], stats["total"]),
            _rate(stats["field_hit"], stats["total"]),
            _rate(stats["contain_hit"], stats["total"]),
        ]
        if has_new_dims:
            cells += [
                _rate(stats["column_hit"], stats["column_expected"]),
                _rate(stats["org_hit"], stats["org_expected"]),
                _rate(stats["antipattern_clean"], stats["antipattern_expected"]),
                _rate(stats["join_hit"], stats["join_expected"]),
                str(stats["null_placeholder_count"]),
            ]
        cells += [f"{stats['avg_elapsed_ms']} ms", str(stats["avg_tokens"])]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("## 3. 逐条明细")
    lines.append("")
    detail_headers = ["#", "难度"]
    if show_category:
        detail_headers.append("分类")
    detail_headers += ["问题", "execStatus", "修复轮数", "表", "字段", "片段"]
    if has_new_dims:
        detail_headers += ["输出列", "org", "反模式", "关联表"]
    detail_headers += ["自动判定", "耗时(ms)", "tokens"]
    lines.append("| " + " | ".join(detail_headers) + " |")
    lines.append("|" + "---|" * len(detail_headers))
    for item in results:
        verdict = "✅ 一次成功" if item.first_pass else ("🟡 修复后成功" if item.correct else "❌ 未通过")
        cells = [str(item.id), item.difficulty]
        if show_category:
            cells.append(item.category or "-")
        cells += [
            item.question,
            item.exec_status or "-",
            str(item.repair_rounds),
            "✅" if item.table_hit else "❌",
            "✅" if item.field_hit else "❌",
            "✅" if item.contain_hit else "❌",
        ]
        if has_new_dims:
            cells += [
                _dim_mark(item.expect_columns, item.column_hit),
                _dim_mark(item.expect_org_nos, item.org_hit),
                _dim_mark(item.forbid_patterns, item.antipattern_ok),
                _dim_mark(item.expect_join_tables, item.join_hit),
            ]
        cells += [verdict, str(item.elapsed_ms), str(item.prompt_tokens + item.completion_tokens)]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")

    failures = [item for item in results if not item.correct]
    if failures:
        lines.append("## 4. 未通过明细（供调优定位）")
        lines.append("")
        for item in failures:
            title = f"### #{item.id} {item.difficulty}"
            if item.category:
                title += f" · {item.category}"
            title += f" · {item.question}"
            lines.append(title)
            lines.append("")
            lines.append(f"- execStatus：`{item.exec_status}`，修复轮数：{item.repair_rounds}")
            if item.error:
                lines.append(f"- 报错：`{item.error[:300]}`")
            lines.append(
                f"- 判定：可执行 {'✅' if item.executable else '❌'} / "
                f"表 {'✅' if item.table_hit else '❌'} / "
                f"字段 {'✅' if item.field_hit else '❌'} / "
                f"片段 {'✅' if item.contain_hit else '❌'}"
            )
            if item.missing_tables:
                lines.append(
                    f"- 缺少期望表：{'、'.join(f'`{table}`' for table in item.missing_tables)}"
                )
            if item.missing_fields:
                lines.append(
                    f"- 缺少期望字段：{'、'.join(f'`{field}`' for field in item.missing_fields)}"
                )
            if (
                item.expect_columns
                or item.expect_org_nos
                or item.forbid_patterns
                or item.expect_join_tables
            ):
                lines.append(
                    f"- 新维度：输出列 {'✅' if item.column_hit else '❌'} / "
                    f"组织编号 {'✅' if item.org_hit else '❌'} / "
                    f"反模式 {'✅' if item.antipattern_ok else '❌'} / "
                    f"关联表 {'✅' if item.join_hit else '❌'}"
                )
            if not item.column_hit:
                actual = "、".join(item.output_columns[:20]) or "未解析到输出列"
                lines.append(
                    f"- 输出列缺失：{'、'.join(f'`{column}`' for column in item.missing_columns)}"
                    f"（实际输出：{actual}）"
                )
            if not item.org_hit:
                lines.append(
                    f"- 组织编号缺失：{'、'.join(f'`{number}`' for number in item.missing_org_nos)}"
                )
            if item.forbid_hits:
                lines.append(
                    f"- 命中反模式：{'、'.join(f'`{pattern}`' for pattern in item.forbid_hits)}"
                )
            if not item.join_hit:
                lines.append(
                    f"- 缺少关联表：{'、'.join(f'`{table}`' for table in item.missing_join_tables)}"
                )
            if item.null_placeholder:
                lines.append("- 含 `NULL AS` 占位（不判错，仅记录；缺列时允许诚实占位）")
            lines.append("")
            lines.append("```sql")
            lines.append(item.sql or "-- 无 SQL")
            lines.append("```")
            lines.append("")
    else:
        lines.append("## 4. 未通过明细")
        lines.append("")
        lines.append("无，全部通过自动判定。")
        lines.append("")

    lines.append("## 5. 结论与调优建议")
    lines.append("")
    if overall["field_hit"] < overall["table_hit"]:
        lines.append("- **字段命中率低于表命中率**：优先补知识库（字段中文名 / 枚举 / 口径字典），或把高频正确写法导入范例库。")
    if overall["executable"] < overall["correct"]:
        lines.append("- **有 SQL 不可执行**：看第 4 节报错，通常是关联字段/函数问题，可补充范例。")
    if overall["first_pass"] < overall["correct"]:
        lines.append("- **修复贡献明显**：一次成功率低于修复后成功率，说明模型首轮不稳定，可考虑提高范例库覆盖或把失败模式写进 GENERATE 规则。")
    if overall.get("column_coverage_rate") is not None and overall["column_coverage_rate"] < 100:
        lines.append(
            f"- **输出列缺列**：`column_coverage_rate` = {overall['column_coverage_rate']:.1f}%，"
            f"平均列覆盖 {overall['column_avg_coverage']:.1f}%，看第 4 节「输出列缺失」定位漏了哪些列。"
        )
    if overall.get("org_filter_rate") is not None and overall["org_filter_rate"] < 100:
        lines.append(
            f"- **组织编号过滤未命中**：`org_filter_rate` = {overall['org_filter_rate']:.1f}%，"
            "检查组织注入/WHERE 条件是否按 `org_no` 过滤。"
        )
    if overall.get("no_antipattern_rate") is not None and overall["no_antipattern_rate"] < 100:
        lines.append(
            f"- **命中反模式**：`no_antipattern_rate` = {overall['no_antipattern_rate']:.1f}%，"
            "看第 4 节「命中反模式」，把正确写法补进范例/口径或加进 GENERATE 规则。"
        )
    if overall.get("null_placeholder_count"):
        lines.append(
            f"- **NULL AS 占位**：{overall['null_placeholder_count']} 题含 `NULL AS`（仅统计；"
            "缺列时是诚实输出，不应当作编造字段）。"
        )
    if not failures:
        lines.append("- 全量通过自动判定；仍需人工核对 10 条左右的业务口径（数字对不对）。")
    lines.append("")
    lines.append("> 注意：本报告是**自动口径**（SQL 能跑 + 表/字段/片段/新维度命中），不等于业务口径正确率；"
                 "业务口径需人工逐条核对。")
    lines.append("")
    return "\n".join(lines)


def _model_names(results: list[QuestionResult]) -> str:
    """从 LLM 日志里看实际返回的模型名。"""
    try:
        with PlatformSession() as db:
            names = db.execute(
                select(LlmCallLog.model).where(LlmCallLog.model.is_not(None)).distinct()
            ).scalars().all()
        return "、".join(f"`{name}`" for name in names if name)
    except Exception:  # noqa: BLE001
        return ""


def _pin_exec_mode_in_process():
    """评测期间在进程内把试跑档位强制为 AUTO。

    不改数据库、不打扰正在用网页联调的人：只覆盖本进程里 orchestrator 的档位读取，
    避免"评测跑到一半有人把档位调成 MANUAL/OFF"导致结果为 UNVERIFIED/SKIPPED。
    注意：`--keep-mode` 时**不调用**本函数（沿用库当前档位，如 epmp SCHEMA → SCHEMA_OK）。
    """
    original = orchestrator._exec_mode
    orchestrator._exec_mode = lambda ds_id=None: "AUTO"
    return original


def _restore_exec_mode_in_process(original) -> None:
    orchestrator._exec_mode = original


def _detect_mode(ds_id: int | None = None) -> str:
    """读取知识库当前试跑档位（只读，不写；失败回落 AUTO）。"""
    try:
        return str(orchestrator._exec_mode(ds_id) or "AUTO").upper()
    except Exception:  # noqa: BLE001 - 读档位失败只影响展示
        return "AUTO"


def _describe_mode(ds_id: int | None, keep_mode: bool) -> str:
    """报告/日志里的试跑档位说明。"""
    if not keep_mode:
        return AUTO_LOCK_MODE_TEXT
    target = f"ds_id={ds_id}" if ds_id is not None else "默认库"
    return f"沿用库当前档位（--keep-mode，{target}）：{_detect_mode(ds_id)}"


# ---------- 入口 ----------
def build_parser() -> argparse.ArgumentParser:
    """命令行参数（拆成纯函数便于单测 --keep-mode 等开关）。"""
    parser = argparse.ArgumentParser(
        description="SQLGen 离线评测（兼容旧评测集；M33-O11-B 支持盲测新指标与 --keep-mode）"
    )
    parser.add_argument("--file", default=str(DEFAULT_FILE), help="评测集 jsonl 路径")
    parser.add_argument("--ds-id", type=int, default=None, help="知识库 id（默认库不传）；epmp 传 2")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="报告输出路径")
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 条")
    parser.add_argument("--difficulty", default=None, help="只跑某一档：EASY/MEDIUM/HARD")
    parser.add_argument("--operator", default="离线评测", help="会话使用人（不落库）")
    parser.add_argument("--save-json", default=None, help="把本次汇总另存为 JSON（供下次对比）")
    parser.add_argument("--compare", default=None, help="读取上一次的 JSON 汇总，报告里生成 v1 vs v2 对比")
    parser.add_argument("--label", default=None, help="本次评测的标签（如 v2-新提示词），写入报告/JSON")
    parser.add_argument(
        "--keep-mode",
        action="store_true",
        help=(
            "不把试跑档位锁定为 AUTO，沿用各知识库当前档位"
            "（如 epmp 结构库 SCHEMA → 只 EXPLAIN → execStatus=SCHEMA_OK 也算可执行）；"
            "盲测集（ds_id=2）建议加"
        ),
    )
    return parser


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    parser = build_parser()
    args = parser.parse_args()

    if not settings.llm_configured:
        print("未配置 DEEPSEEK_API_KEY，无法评测。")
        return 1
    return _cli_run(args)


def _cli_run(args) -> int:
    """评测主流程（默认进程内锁定 AUTO；--keep-mode 时沿用各库当前档位）。"""
    schema_context.refresh()
    questions = load_questions(Path(args.file), args.limit, args.difficulty)
    if not questions:
        print("没有可评测的题目。")
        return 1

    keep_mode = bool(getattr(args, "keep_mode", False))
    mode_text = _describe_mode(args.ds_id, keep_mode)
    print(
        f"开始评测：{len(questions)} 条，档位 {mode_text}，"
        f"知识库 ds_id={args.ds_id or '默认'}，模型 {settings.llm_model}"
    )
    if not keep_mode and args.ds_id is not None and _detect_mode(args.ds_id) == "SCHEMA":
        print(
            f"提示：知识库 ds_id={args.ds_id} 当前为 SCHEMA 档位（结构库）；默认仍按旧行为锁定 AUTO。"
            "若希望按结构库 EXPLAIN 判定（execStatus=SCHEMA_OK 也算可执行），请加 --keep-mode。"
        )

    results: list[QuestionResult] = []
    started = time.perf_counter()
    pinned_mode = not keep_mode
    original_exec_mode = _pin_exec_mode_in_process() if pinned_mode else None
    try:
        for index, item in enumerate(questions, start=1):
            result = evaluate_one(item, args.operator, args.ds_id)
            results.append(result)
            verdict = "一次成功" if result.first_pass else ("修复后成功" if result.correct else "未通过")
            print(
                f"[{index}/{len(questions)}] #{result.id} {result.difficulty} "
                f"{result.exec_status} 修复{result.repair_rounds}轮 {verdict} "
                f"{result.elapsed_ms}ms"
            )
    finally:
        if pinned_mode:
            _restore_exec_mode_in_process(original_exec_mode)

    baseline = None
    if args.compare:
        compare_path = Path(args.compare)
        if not compare_path.exists():
            print(f"找不到对比基线：{compare_path}")
            return 1
        baseline = json.loads(compare_path.read_text(encoding="utf-8"))
        print(f"已加载对比基线：{baseline.get('label', compare_path.name)}")

    report = build_report(
        results, Path(args.file), baseline=baseline, mode_text=mode_text
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    total_elapsed = time.perf_counter() - started

    label = args.label or f"评测 {now_shanghai().strftime('%Y-%m-%d %H:%M')}"
    summary = _summary_json(results, Path(args.file), label, mode_text=mode_text)
    if args.save_json:
        save_path = Path(args.save_json)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"汇总 JSON 已写入：{save_path}")

    overall = _group_stats(results)
    print("\n===== 评测完成 =====")
    print(f"报告已写入：{output}")
    print(f"总耗时：{total_elapsed:.1f} 秒")
    for level in LEVELS:
        stats = _group_stats([item for item in results if item.difficulty == level])
        if stats["total"]:
            print(
                f"{level:<6} {stats['total']:>2} 条 | 一次成功率 {_rate(stats['first_pass'], stats['total'])} "
                f"| 修复后成功率 {_rate(stats['correct'], stats['total'])} "
                f"| 可执行率 {_rate(stats['executable'], stats['total'])}"
            )
    print(
        f"整体   {overall['total']:>2} 条 | 一次成功率 {_rate(overall['first_pass'], overall['total'])} "
        f"| 修复后成功率 {_rate(overall['correct'], overall['total'])} "
        f"| 可执行率 {_rate(overall['executable'], overall['total'])}"
    )
    print(
        f"新指标：输出列完整率 {_rate(overall['column_hit'], overall['column_expected'])}"
        f" | 组织过滤 {_rate(overall['org_hit'], overall['org_expected'])}"
        f" | 反模式零触发 {_rate(overall['antipattern_clean'], overall['antipattern_expected'])}"
        f" | 关联表 {_rate(overall['join_hit'], overall['join_expected'])}"
        f" | NULL AS 占位 {overall['null_placeholder_count']} 题"
    )
    print(
        f"tokens 输入 {overall['prompt_tokens']} / 输出 {overall['completion_tokens']}，"
        f"平均 Prompt Tokens {overall['avg_prompt_tokens']}，"
        f"成本约 {overall['total_cost']:.4f} 元"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
