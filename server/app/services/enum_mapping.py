"""字段 → 代码类型/枚举值的统一解析（M14）。

**唯一真相**：`field-codes` 接口和 `schema_context` 注入枚举都必须调用本函数，
避免"页面有值但 prompt 没注入"的两套逻辑。

优先级：
1. t_column_dict.code_type（人工/SQL 反推/SYNC，最权威）
2. 列名转驼峰推断，命中 t_code_dict（兜底；裸列名 status/type/mode 等歧义词不做推断）
3. t_column_enum（示例库机制：字段采样枚举）
4. 都没有 → None + hint（不注入、不报错）
"""

from dataclasses import dataclass, field

# 存储来源（t_column_dict.code_type_source）
SOURCE_SQL = "SQL"
SOURCE_SYNC = "SYNC"
SOURCE_AI = "AI"
SOURCE_MANUAL = "MANUAL"

# 裸列名歧义词黑名单（M33-P1 O2）：
# 这些列名太通用（ac_user.status_、m_c_market_userinfo.status/type、各类 mode/flag），
# 驼峰兜底会把它们误绑到其他表的 statusCode/typeCode 等语义上；只有显式
# t_column_dict.code_type / t_column_enum 才允许绑定枚举。
_GENERIC_INFER_BLOCKLIST = {
    "status",
    "status_",
    "type",
    "type_",
    "category",
    "flag",
    "state",
    "code",
    "level",
    "kind",
    "mode",
}


def code_type_candidates(column_name: str) -> list[str]:
    """列名 → 可能的 code_type 候选（下划线转驼峰等）。

    例：elec_type_code -> [elec_type_code, elec_type, elecType, elecTypeCode]
    """
    lowered = column_name.lower()
    if lowered.endswith("_code"):
        base = column_name[: -len("_code")]
    else:
        base = column_name
    parts = [part for part in base.replace("-", "_").split("_") if part]
    camel = parts[0] + "".join(part[:1].upper() + part[1:] for part in parts[1:]) if parts else base
    candidates = [column_name, base, camel, camel + "Code"]
    seen: set[str] = set()
    result: list[str] = []
    for item in candidates:
        key = item.lower()
        if key and key not in seen:
            seen.add(key)
            result.append(item)
    return result


@dataclass
class CodeResolution:
    """一个字段的代码解析结果。"""

    code_type: str | None = None
    # 存储的 code_type_source（SQL/SYNC/AI/MANUAL）；推断兜底为 None
    code_type_source: str | None = None
    # 值是来自代码字典还是字段枚举
    value_source: str | None = None  # CODE_DICT / COLUMN_ENUM / None
    pairs: list[tuple[str, str]] = field(default_factory=list)
    # 解析方式：COLUMN_FIELD / INFERRED / COLUMN_ENUM / None
    resolved_by: str | None = None
    hint: str | None = None


def resolve_column_codes(
    column_name: str,
    stored_code_type: str | None,
    stored_source: str | None,
    code_dict: dict[str, dict[str, str]],
    field_enums: list[tuple[str, str]] | None = None,
) -> CodeResolution:
    """按统一优先级解析字段对应的代码类型和值。

    code_dict: {code_type(小写): {value: name}}
    field_enums: [(value, label)]，来自 t_column_enum（已审核）
    """
    stored = (stored_code_type or "").strip()
    if stored:
        values = code_dict.get(stored.lower(), {})
        if values:
            return CodeResolution(
                code_type=stored,
                code_type_source=stored_source,
                value_source="CODE_DICT",
                pairs=sorted(values.items()),
                resolved_by="COLUMN_FIELD",
            )
        return CodeResolution(
            code_type=stored,
            code_type_source=stored_source,
            value_source=None,
            pairs=[],
            resolved_by="COLUMN_FIELD",
            hint=f"字段已配置 code_type={stored}，但代码字典里没有该类型（可能未同步）",
        )

    # 2) 驼峰推断（只当 t_code_dict 真能命中才采用；裸列名歧义词跳过）
    if column_name.strip().lower() not in _GENERIC_INFER_BLOCKLIST:
        for candidate in code_type_candidates(column_name):
            values = code_dict.get(candidate.lower(), {})
            if values:
                return CodeResolution(
                    code_type=candidate,
                    code_type_source=None,
                    value_source="CODE_DICT",
                    pairs=sorted(values.items()),
                    resolved_by="INFERRED",
                )

    # 3) 字段采样枚举（demo 机制）
    if field_enums:
        return CodeResolution(
            code_type=None,
            code_type_source=None,
            value_source="COLUMN_ENUM",
            pairs=list(field_enums),
            resolved_by="COLUMN_ENUM",
        )

    # 4) 都没有
    return CodeResolution(
        code_type=None,
        code_type_source=None,
        value_source=None,
        pairs=[],
        resolved_by=None,
        hint="该字段既没有配置 code_type，也无法推断/字段枚举（枚举值不会注入 prompt）",
    )
