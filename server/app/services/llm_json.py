"""LLM 输出的 JSON 解析与容错（docs/03 §5）。

模型可能返回 markdown 围栏、前后带说明文字，这里做统一清洗。
"""

import json
import logging
import re

logger = logging.getLogger(__name__)


def parse_json_object(content: str) -> dict | None:
    """从模型返回的文本里解析出第一个 JSON 对象。

    处理三种常见情况：
    1. 纯 JSON
    2. ```json ... ``` 围栏
    3. JSON 前后有多余解释文字（取第一个 { 到最后一个 }）
    """
    if not content:
        return None
    text = content.strip()

    # 去掉 markdown 代码围栏
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.S | re.I)
    if fence:
        text = fence.group(1).strip()

    # 取第一个 { 到最后一个 }
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        logger.warning("模型输出里找不到 JSON 对象：%s", content[:200])
        return None

    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        logger.warning("模型输出 JSON 解析失败：%s（内容：%s）", exc, content[:300])
        return None

    if not isinstance(data, dict):
        logger.warning("模型输出的 JSON 不是对象：%s", content[:200])
        return None
    return data


def normalize_llm_sql_json(content: str) -> dict | None:
    """解析生成结果：返回 {sql, explain, assumptions, tables, confidence}。

    sql 为空时返回 None（交给上层触发修复）。
    """
    data = parse_json_object(content)
    if data is None:
        return None

    sql = str(data.get("sql") or "").strip()
    if not sql:
        logger.warning("模型输出的 sql 字段为空：%s", content[:200])
        return None

    # 容错：assumptions / tables 必须是字符串数组
    assumptions = data.get("assumptions")
    if not isinstance(assumptions, list):
        assumptions = []
    assumptions = [str(item) for item in assumptions if item is not None]

    tables = data.get("tables")
    if not isinstance(tables, list):
        tables = []
    tables = [str(item) for item in tables if item is not None]

    # confidence 缺失按 0.5 处理（docs/03 §5）
    try:
        confidence = float(data.get("confidence", 0.5))
    except (TypeError, ValueError):
        confidence = 0.5
    confidence = min(max(confidence, 0.0), 1.0)

    return {
        "sql": sql,
        "explain": str(data.get("explain") or "").strip(),
        "assumptions": assumptions,
        "tables": tables,
        "confidence": confidence,
    }
