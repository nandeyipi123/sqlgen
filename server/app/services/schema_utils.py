"""多 Schema 表名解析与归一化工具。

约定：
- 单 Schema 知识库（schema_name == ""）：table_name 存裸表名（如 m_c_cons）；
- 多 Schema 知识库（schema_name != ""）：table_name 存带库名前缀的全限定名
  （如 wj_pro_epmp.m_c_cons、wj_pro_ntwx.ac_org）。
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping

_FILTER_COL_SPLIT = re.compile(r"[,，;；\s]+")


def split_table_name(full_name: str, default_schema: str = "") -> tuple[str, str]:
    """拆分 `schema.table` 或裸表名为 `(schema, bare_table)`。

    兼容反引号包裹（如 `` `wj_pro_epmp`.`m_c_cons` ``）和多余空白；
    裸表名时返回 `(default_schema, bare_table)`。
    """
    raw = (full_name or "").strip()
    default = (default_schema or "").strip().strip("`")
    if not raw:
        return default, ""
    parts = [part.strip().strip("`") for part in raw.split(".") if part.strip().strip("`")]
    if len(parts) >= 2:
        return parts[-2], parts[-1]
    if len(parts) == 1:
        return default, parts[0]
    return default, ""


def bare_table_name(full_name: str) -> str:
    """去掉库名前缀，返回裸表名（如 `wj_pro_epmp.m_c_cons` -> `m_c_cons`）。"""
    _, bare = split_table_name(full_name)
    return bare


def is_multi_schema(table_names: Iterable[str]) -> bool:
    """只要任一表名包含 `.`（即带 schema 前缀）即判定为多 Schema 模式。"""
    return any("." in str(name) for name in (table_names or ()))


def resolve_table_name(
    name: str,
    known_lower: Mapping[str, str] | Collection[str],
    default_schema: str = "",
) -> str | None:
    """把表名（显式 `schema.table` 或裸表名）解析到已知表集合里的规范名。

    优先级：
    1. 显式带 `.` 的 `schema.table` 直接精确匹配（大小写不敏感）；
    2. 裸表名：先尝试直接匹配（兼容单 Schema），再尝试 `f"{default_schema}.{name}"`；
    3. 若仍未命中且所有已知表里恰有 1 张表的裸名与之相同（无歧义），返回该表；否则返回 None。
    """
    raw = (name or "").strip()
    if not raw or not known_lower:
        return None

    if isinstance(known_lower, Mapping):
        known_map: dict[str, str] = {
            str(key).strip().lower(): value for key, value in known_lower.items()
        }
    else:
        known_map = {str(item).strip().lower(): str(item) for item in known_lower}

    schema, bare = split_table_name(raw)
    if not bare:
        return None

    if schema:
        qualified = f"{schema}.{bare}".lower()
        if qualified in known_map:
            return known_map[qualified]
        return known_map.get(raw.strip("`").lower())

    bare_lower = bare.lower()
    if bare_lower in known_map:
        return known_map[bare_lower]

    default = (default_schema or "").strip().strip("`")
    if default:
        candidate = f"{default}.{bare}".lower()
        if candidate in known_map:
            return known_map[candidate]

    matches = [
        value
        for key, value in known_map.items()
        if bare_table_name(key).lower() == bare_lower
    ]
    if len(matches) == 1:
        return matches[0]
    return None


def parse_required_filter_cols(raw: str | None) -> list[str]:
    """解析 `required_filter_cols` 逗号分隔字符串为保序去重的字段名列表。"""
    if not raw:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for part in _FILTER_COL_SPLIT.split(str(raw)):
        cleaned = part.strip().strip("`")
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result
