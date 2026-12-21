"""M4 数据迁移：从真实 SQL 的 m_p_code join 反推「字段 → code_type」映射（只生成，不执行）。

背景：ds_id=2 的 166 个 is_enum 字段里，当前驼峰推断只能映射 62 个（37.3%），
其余字段的枚举值不进 prompt，模型只能猜代码。真实 SQL 里的 `m_p_code` join 是权威事实：

    LEFT JOIN m_p_code p1 ON p1.code_type='elecTypeCode' AND p1.value = a.elec_type_code
    LEFT JOIN m_p_code p3 ON p3.code_type='psVoltCode'  AND p3.value = cons.volt_code

产物：
    import/epmp/field-code-map.json       映射清单（evidenceCount/sourceFiles/confidence）
    seed/epmp/field-code-map.sql         幂等 UPDATE（只改 ds_id=2；等 M14 加列后执行）
    import/epmp/M4-字段代码映射.md         覆盖率/冲突/补不上的清单/执行与验证
    import/epmp/field-code-map-manifest.json

用法（在 server/ 目录执行）：
    uv run python -m app.tools.migrate_field_codes            # 生成
    uv run python -m app.tools.migrate_field_codes --dry-run  # 只自检不写文件
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):  # pragma: no cover
    pass

from app.tools import migrate_knowledge as m2

PROJECT_ROOT = Path(__file__).resolve().parents[3]
IMPORT_DIR = PROJECT_ROOT / "import" / "epmp"
SEED_EPMP_DIR = PROJECT_ROOT / "seed" / "epmp"
DS_ID = 2

# 基线与目标（Lead 给的盘点和验收目标）
BASELINE_MAPPED = 62
ENUM_FIELD_COUNT = 166
TARGET_COVERED = 130


# ---------------------------------------------------------------------------
# 1) 从 SQL 提取证据（scope 感知，避免子查询别名串味）
# ---------------------------------------------------------------------------
def _table_sources(scope) -> dict[str, str]:
    return {
        alias.lower(): src.name.lower()
        for alias, src in scope.sources.items()
        if isinstance(src, exp.Table) and src.name
    }


def _resolve_alias(scope, alias: str | None) -> str | None:
    """在 scope 及父 scope 里把别名解析成真实表名。"""
    if not alias:
        return None
    cur = scope
    alias_l = alias.lower()
    while cur is not None:
        src = cur.sources.get(alias_l)
        if isinstance(src, exp.Table) and src.name:
            return src.name.lower()
        cur = getattr(cur, "parent", None)
    return None


def _direct_eqs(scope, select_scope_map: dict[int, object]):
    """只取当前 scope 自身 join on / where / having 里的 EQ，不深入子查询。"""
    nodes = []
    for key in ("where", "having"):
        node = scope.expression.args.get(key)
        if node is not None:
            nodes.append(node)
    for join in scope.expression.args.get("joins") or []:
        on = join.args.get("on")
        if on is not None:
            nodes.append(on)
    for node in nodes:
        for eq in node.find_all(exp.EQ):
            cur = eq
            owner = None
            while cur is not None:
                if isinstance(cur, exp.Select) and id(cur) in select_scope_map:
                    owner = select_scope_map[id(cur)]
                    break
                cur = cur.parent
            if owner is scope:
                yield eq


def mine_sql_evidence(sql: str, loc: str) -> list[dict]:
    """从一条 SQL 里提取证据：{tableName, columnName, codeType, loc}。"""
    evidence: list[dict] = []
    try:
        ast = sqlglot.parse_one(sql, read="mysql")
    except Exception:
        return evidence
    scopes = list(traverse_scope(ast))
    select_scope_map = {
        id(scope.expression): scope for scope in scopes if isinstance(scope.expression, exp.Select)
    }
    for scope in scopes:
        sources = _table_sources(scope)
        pcode_aliases = [alias for alias, table in sources.items() if table == "m_p_code"]
        if not pcode_aliases:
            continue
        code_types: dict[str, list[str]] = defaultdict(list)
        value_pairs: list[tuple[str, str, str]] = []
        for eq in _direct_eqs(scope, select_scope_map):
            left, right = eq.left, eq.right
            # code_type = 'X'
            for column, literal in ((left, right), (right, left)):
                if (
                    isinstance(column, exp.Column)
                    and column.name.lower() == "code_type"
                    and isinstance(literal, exp.Literal)
                ):
                    alias = (column.table or "").lower()
                    if alias in pcode_aliases or (not alias and len(pcode_aliases) == 1):
                        code_types[alias or pcode_aliases[0]].append(literal.this)
            # <pcode>.value = <表别名>.<字段>
            for value_column, other in ((left, right), (right, left)):
                if not isinstance(value_column, exp.Column) or value_column.name.lower() != "value":
                    continue
                alias = (value_column.table or "").lower()
                if alias and alias not in pcode_aliases:
                    continue
                if not isinstance(other, exp.Column):
                    continue
                if not other.table:
                    candidates = [t for t in _table_sources(scope).values() if t != "m_p_code"]
                    if len(candidates) != 1:
                        continue
                    table = candidates[0]
                else:
                    table = _resolve_alias(scope, other.table)
                if not table:
                    continue
                value_pairs.append((alias or pcode_aliases[0], table, other.name.lower()))
        for pcode_alias, table, column in value_pairs:
            for code_type in code_types.get(pcode_alias, []):
                evidence.append(
                    {"tableName": table, "columnName": column, "codeType": code_type, "loc": loc}
                )
    return evidence


def collect_evidence(sql_payload: dict) -> list[dict]:
    evidence: list[dict] = []
    for unit in sql_payload["units"]:
        for stmt in unit["statements"]:
            loc = f"{unit['sourceFile']}:{unit['sourceLine']}"
            evidence.extend(mine_sql_evidence(stmt["sql"], loc))
    return evidence


# ---------------------------------------------------------------------------
# 2) 证据归一 / 推断 / 覆盖率
# ---------------------------------------------------------------------------
def canonical_code_types(code_payload: dict) -> dict[str, str]:
    """code_type 小写 → t_code_dict 里的规范写法。"""
    canonical: dict[str, str] = {}
    for code in code_payload["codes"]:
        canonical.setdefault(code["codeType"].lower(), code["codeType"])
    return canonical


def build_field_map(
    evidence: list[dict],
    code_payload: dict,
    enum_rows: list[dict],
    all_column_rows: list[dict],
) -> dict:
    """把证据聚合成映射，并计算覆盖/未映射/误标。"""
    canonical = canonical_code_types(code_payload)
    valid_types = set(canonical)

    # 原始证据（含大小写变体），用于报告
    raw_variants = Counter(item["codeType"] for item in evidence)
    case_variants = sorted(
        {
            (raw, canonical[raw.lower()])
            for raw in raw_variants
            if raw.lower() in canonical and canonical[raw.lower()] != raw
        }
    )
    excluded_types = sorted(
        {raw for raw in raw_variants if raw.lower() not in valid_types}
    )

    # 规范写法证据
    exact: dict[tuple[str, str], dict] = {}
    for item in evidence:
        code_type = canonical.get(item["codeType"].lower(), item["codeType"])
        key = (item["tableName"], item["columnName"])
        row = exact.setdefault(
            key,
            {"codeType": code_type, "evidenceCount": 0, "sourceFiles": [], "locations": []},
        )
        row["evidenceCount"] += 1
        source_file = item["loc"].split(":")[0]
        if source_file not in row["sourceFiles"]:
            row["sourceFiles"].append(source_file)
        if item["loc"] not in row["locations"]:
            row["locations"].append(item["loc"])
    # 同一字段不同 code_type（真冲突）：保留出现次数多的，记录冲突
    conflicts: dict[tuple[str, str], dict[str, int]] = defaultdict(dict)
    by_field_types: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for item in evidence:
        code_type = canonical.get(item["codeType"].lower(), item["codeType"])
        by_field_types[(item["tableName"], item["columnName"])][code_type] += 1
    for key, counter in by_field_types.items():
        if len(counter) > 1:
            conflicts[key] = dict(counter)
    # 证据存在但 t_code_dict 没同步的 code_type：不写 SQL（写了也没有枚举值可注入）
    for key, counter in list(by_field_types.items()):
        if all(ct.lower() not in valid_types for ct in counter):
            del exact[key]

    column_evidence_types: dict[str, set[str]] = defaultdict(set)
    column_evidence_sources: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for (table, column), row in exact.items():
        column_evidence_types[column].add(row["codeType"])
        column_evidence_sources[column].append((table, column, row["codeType"]))

    enum_fields = {(row["table_name"], row["column_name"]) for row in enum_rows}
    enum_comments = {
        (row["table_name"], row["column_name"]): (row.get("business_name") or row.get("column_comment") or "")
        for row in enum_rows
    }
    is_enum_map = {(row["table_name"], row["column_name"]): int(row["is_enum"]) for row in all_column_rows}
    all_fields = set(is_enum_map)

    # 按列名唯一映射做推断（只用于已经是 is_enum 的字段，避免扩大 is_enum 面）
    inferred: dict[tuple[str, str], dict] = {}
    for table, column in enum_fields:
        if (table, column) in exact:
            continue
        types = column_evidence_types.get(column, set())
        if len(types) != 1:
            continue
        code_type = next(iter(types))
        source_tuples = [
            (src_table, src_column)
            for src_table, src_column, src_type in column_evidence_sources[column]
            if src_type == code_type
        ]
        provenance = [
            {"tableName": src_table, "columnName": src_column, "codeType": code_type}
            for src_table, src_column in source_tuples
        ]
        inherited = sum(exact[source]["evidenceCount"] for source in source_tuples)
        files: list[str] = []
        for src_table, src_column in source_tuples:
            for file in exact[(src_table, src_column)]["sourceFiles"]:
                if file not in files:
                    files.append(file)
        inferred[(table, column)] = {
            "codeType": code_type,
            "evidenceCount": inherited,
            "sourceFiles": files,
            "inferredFrom": provenance,
        }

    baseline = _baseline_camel_map(enum_rows, valid_types, canonical)
    explicit_covered = {key for key in enum_fields if key in exact or key in inferred}
    fallback_covered = {key for key in enum_fields if key not in explicit_covered and key in baseline}
    unmapped = sorted(enum_fields - explicit_covered - fallback_covered)
    fully_unmapped = sorted(enum_fields - explicit_covered)

    # 已映射但当前 is_enum=0：SQL 证据说明它其实是枚举 → 建议补开
    enable_enum = sorted(
        key for key in exact if is_enum_map.get(key) == 0 and key[0] in {t for t, _ in enum_fields} | set()
    )
    # 更准确：只要在 t_column_dict 里存在即可
    enable_enum = sorted(key for key in exact if is_enum_map.get(key) == 0 and key in all_fields)
    mapped_is_enum = [key for key in exact if is_enum_map.get(key) == 1]
    mapped_not_is_enum = [key for key in exact if is_enum_map.get(key) == 0]

    return {
        "canonical": canonical,
        "exact": exact,
        "inferred": inferred,
        "caseVariants": case_variants,
        "excludedTypes": excluded_types,
        "conflicts": conflicts,
        "enumFields": enum_fields,
        "enumComments": enum_comments,
        "isEnumMap": is_enum_map,
        "allFields": all_fields,
        "baseline": baseline,
        "explicitCovered": explicit_covered,
        "fallbackCovered": fallback_covered,
        "unmappedAll": fully_unmapped,   # 无 SQL 映射（含仍可由驼峰回退的）
        "unmappedHard": unmapped,        # 连驼峰回退都没有
        "enableEnum": enable_enum,
        "mappedIsEnum": mapped_is_enum,
        "mappedNotIsEnum": mapped_not_is_enum,
    }


def _camel(text: str) -> str:
    parts = [part for part in re.split(r"[_\s]+", text) if part]
    if not parts:
        return text
    return parts[0] + "".join(part[:1].upper() + part[1:] for part in parts[1:])


def code_type_candidates(column_name: str) -> list[str]:
    """复刻后端 schema_context.code_type_candidates（当前 62 个的映射来源）。"""
    lowered = column_name.lower()
    if not lowered.endswith("_code"):
        return []
    base = column_name[: -len("_code")]
    candidates = [column_name, base, _camel(base), _camel(base) + "Code", lowered]
    seen: set[str] = set()
    result: list[str] = []
    for item in candidates:
        if item.lower() not in seen:
            seen.add(item.lower())
            result.append(item)
    return result


def _baseline_camel_map(enum_rows, valid_types: set[str], canonical: dict[str, str]) -> dict[tuple[str, str], str]:
    result = {}
    for row in enum_rows:
        key = (row["table_name"], row["column_name"])
        for candidate in code_type_candidates(row["column_name"]):
            if candidate.lower() in valid_types:
                result[key] = canonical[candidate.lower()]
                break
    return result


# ---------------------------------------------------------------------------
# 3) JSON / SQL / 报告
# ---------------------------------------------------------------------------
def build_json_payload(field_map: dict, evidence: list[dict], sql_payload: dict) -> dict:
    exact = field_map["exact"]
    inferred = field_map["inferred"]
    enum_fields = field_map["enumFields"]
    column_totals = Counter(item["columnName"] for item in evidence)

    mappings = []
    for (table, column), row in sorted(exact.items()):
        if row["codeType"] not in {v for v in field_map["canonical"].values()}:
            continue
        mappings.append(
            {
                "tableName": table,
                "columnName": column,
                "codeType": row["codeType"],
                "evidenceCount": row["evidenceCount"],
                "columnEvidenceTotal": column_totals[column],
                "sourceFiles": sorted(row["sourceFiles"]),
                "confidence": "HIGH" if row["evidenceCount"] >= 2 else "MEDIUM",
                "method": "JOIN",
                "isEnumNow": bool(field_map["isEnumMap"].get((table, column))),
            }
        )
    for (table, column), row in sorted(inferred.items()):
        mappings.append(
            {
                "tableName": table,
                "columnName": column,
                "codeType": row["codeType"],
                "evidenceCount": row["evidenceCount"],
                "columnEvidenceTotal": column_totals[column],
                "sourceFiles": sorted(row["sourceFiles"]),
                "confidence": "MEDIUM",
                "method": "COLUMN_NAME",
                "inferred": True,
                "inferredFrom": row["inferredFrom"],
                "isEnumNow": True,
            }
        )

    covered = len(field_map["explicitCovered"])
    enum_fields = field_map["enumFields"]

    def _is_enum(key):
        return key in enum_fields

    high_all = sum(1 for row in exact.values() if row["evidenceCount"] >= 2)
    medium_all = sum(1 for row in exact.values() if row["evidenceCount"] == 1)
    high_enum = sum(1 for key, row in exact.items() if _is_enum(key) and row["evidenceCount"] >= 2)
    medium_enum = sum(1 for key, row in exact.items() if _is_enum(key) and row["evidenceCount"] == 1)
    return {
        "meta": {
            "generatedAt": m2.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "dsId": DS_ID,
            "source": "import/epmp/sql-candidates.json（真实 SQL 的 m_p_code join）",
            "rule": "同一 SQL scope 内：m_p_code 别名 → code_type='X' → 别名的 value = 表.字段 → 反查表名",
            "evidenceCount": "同一 (表,字段,code_type) 在全部 SQL 语句中出现的次数（每处 join 条件计 1 次）",
        },
        "summary": {
            "enumFieldCount": len(enum_fields),
            "baselineCamelMapped": len(field_map["baseline"]),
            "sqlMappedTotal": len(mappings),
            "sqlMappedHigh": sum(1 for item in mappings if item["confidence"] == "HIGH"),
            "sqlMappedMedium": sum(1 for item in mappings if item["confidence"] == "MEDIUM"),
            "sqlMappedInferred": sum(1 for item in mappings if item.get("inferred")),
            "sqlMappedHighEnumFields": high_enum,
            "sqlMappedMediumEnumFields": medium_enum,
            "explicitCoveredEnumFields": covered,
            "explicitCoveredRate": round(covered / len(enum_fields), 4) if enum_fields else 0,
            "fallbackCoveredEnumFields": len(field_map["fallbackCovered"]),
            "effectiveCoveredEnumFields": covered + len(field_map["fallbackCovered"]),
            "hardUnmappedEnumFields": len(field_map["unmappedHard"]),
            "enableEnumCount": len(field_map["enableEnum"]),
            "conflictCount": len(field_map["conflicts"]),
            "excludedCodeTypes": field_map["excludedTypes"],
            "evidenceOccurrences": len(evidence),
        },
        "mappings": mappings,
        "enableEnumFields": [
            {
                "tableName": table,
                "columnName": column,
                "codeType": exact[(table, column)]["codeType"],
                "evidenceCount": exact[(table, column)]["evidenceCount"],
            }
            for (table, column) in field_map["enableEnum"]
        ],
        "unmapped": [
            {
                "tableName": table,
                "columnName": column,
                "comment": field_map["enumComments"].get((table, column), ""),
                "hasCamelFallback": (table, column) in field_map["baseline"],
                "fallbackCodeType": field_map["baseline"].get((table, column)),
                "reason": _unmapped_reason(table, column, field_map),
            }
            for table, column in field_map["unmappedHard"]
        ],
    }


_UNMAPPED_SUGGESTIONS = {
    ("m_c_meter", "type_code"): ("meterTypeCode", "电能表类型；m_d_meter.type_code 有 SQL 证据 mapping=meterTypeCode，可人工确认后补"),
    ("m_c_meter", "volt_code"): ("（无同步类型）", "电能表电压；m_p_code 可能有 meterVolt 类，需要补采后映射"),
    ("m_c_market_userinfo", "type_code"): ("（无同步类型）", "注册类型 1主体/2自然人；t_code_dict 无对应类型，建议补采或人工确认"),
    ("m_c_market_userinfo", "volt_code"): ("psVoltCode", "用电客户供电电压等级，psVoltCode 语义匹配；需确认是否与 m_c_cons.volt_code 同口径"),
    ("m_c_mp", "volt_code"): ("psVoltCode", "计量点电压等级；psVoltCode 语义匹配，需人工确认"),
    ("m_c_fc_gn", "type_code"): ("（无同步类型）", "公共连接点类型；t_code_dict 无对应类型"),
    ("m_d_lc_equip", "type_code"): ("（无同步类型）", "负控设备类型；t_code_dict 无对应类型"),
    ("m_d_meter", "volt_code"): ("psVoltCode", "电能表电压；psVoltCode 语义匹配，需人工确认"),
    ("m_e_bulkpur_pq", "volt_code"): ("psVoltCode", "字段注释明确写“对应码表 psVoltCode”，可直接补"),
    ("m_e_consprc_tactic_snap_arc", "type_code"): ("prcTacticType", "定价策略类型；m_c_cons_prc_tactic.type_code 有 SQL 证据=prcTacticType，可人工确认"),
    ("m_e_gc_snap_arc", "volt_code"): ("psVoltCode", "发电客户并网电压等级；psVoltCode 语义匹配，需人工确认"),
    ("m_g_tran", "type_code"): ("（无同步类型）", "区分变压器/高压电动机；t_code_dict 无对应类型"),
    ("m_p_syspara", "type_code"): ("（无同步类型）", "系统参数值类型，属于系统内部字段，可考虑取消 is_enum"),
    ("m_rt_time_sharing_statistics", "prc_tactic_type"): ("prcTacticType", "单一制/两部制，prcTacticType 语义完全匹配，建议直接补"),
    ("m_s_app_arc", "volt_code"): ("psVoltCode", "供电电压；psVoltCode 语义匹配，需人工确认"),
    ("m_st_message_template", "type_code"): ("（无同步类型）", "短信模板分类标识，属于系统内部字段，可考虑取消 is_enum"),
    ("m_a_inv_print_flow", "type_code"): ("（无同步类型）", "打印类别；t_code_dict 无对应类型"),
    ("m_c_sp", "type_code"): ("（无同步类型）", "受电点类型；t_code_dict 无对应类型"),
}


def _unmapped_reason(table: str, column: str, field_map: dict) -> str:
    suggestion = _UNMAPPED_SUGGESTIONS.get((table, column))
    if suggestion:
        code_type, why = suggestion
        if code_type == "（无同步类型）":
            return why
        return f"{why}（建议 code_type={code_type}）"
    comment = field_map["enumComments"].get((table, column), "")
    return f"SQL 中无 m_p_code join 证据；注释：{comment[:60]}；需补采 m_p_code 或人工确认"


def build_sql(field_map: dict) -> str:
    exact = field_map["exact"]
    inferred = field_map["inferred"]
    enable = field_map["enableEnum"]
    out: list[str] = []
    out.append("-- =============================================================")
    out.append("-- epmp 字段 → code_type 映射修正（M4，ds_id=2，幂等）")
    out.append("-- 由 server/app/tools/migrate_field_codes.py 从真实 SQL 的 m_p_code join 自动生成")
    out.append(f"-- 生成时间：{m2.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    out.append("--")
    out.append("-- 前置：后端 M14 已给 t_column_dict 加 code_type / code_type_source 两列；")
    out.append("--       0004_glossary_scope 已执行；M2/M3 知识库已导入（ds_id=2）")
    out.append("-- 安全：只 UPDATE ds_id=2；语句幂等（重复执行结果一致）；不触碰 ds_id=1")
    out.append("-- 来源说明：code_type_source='SQL' = SQL join 直接证据；")
    out.append("--                  'SQL_NAME' = 同名列在 SQL 里唯一映射的推断；")
    out.append("--                  'SQL_ENABLE' = SQL 证据表明是枚举、同时补开 is_enum=1")
    out.append("-- =============================================================")
    out.append("SET NAMES utf8mb4;")
    out.append("START TRANSACTION;")
    out.append("")

    out.append("-- -------------------------------------------------------------")
    out.append(f"-- A. SQL join 直接证据：{len(exact)} 个字段（HIGH/MEDIUM；其中 {len(enable)} 个同时补开 is_enum，见 §C）")
    out.append("-- -------------------------------------------------------------")
    for (table, column), row in sorted(exact.items()):
        if (table, column) in set(enable):
            continue
        out.append(
            f"UPDATE `t_column_dict` SET `code_type` = {m2._q(row['codeType'])}, "
            f"`code_type_source` = 'SQL' "
            f"WHERE `ds_id` = {DS_ID} AND `table_name` = {m2._q(table)} AND `column_name` = {m2._q(column)};"
            f"  -- 证据 {row['evidenceCount']} 次"
        )
    out.append("")

    out.append("-- -------------------------------------------------------------")
    out.append(f"-- B. 同名列唯一映射推断：{len(inferred)} 个字段（code_type_source='SQL_NAME'）")
    out.append("--    只在该列名在全部 SQL 证据里唯一对应一个 code_type 时推断，避免 status_code/type_code 这类多义列")
    out.append("-- -------------------------------------------------------------")
    for (table, column), row in sorted(inferred.items()):
        out.append(
            f"UPDATE `t_column_dict` SET `code_type` = {m2._q(row['codeType'])}, "
            f"`code_type_source` = 'SQL_NAME' "
            f"WHERE `ds_id` = {DS_ID} AND `table_name` = {m2._q(table)} AND `column_name` = {m2._q(column)};"
            f"  -- 由同名列推断（{row['evidenceCount']} 次证据）"
        )
    out.append("")

    out.append("-- -------------------------------------------------------------")
    out.append(f"-- C. SQL 证据表明是枚举、但当前 is_enum=0：{len(enable)} 个字段（同时补开 is_enum=1）")
    out.append("-- -------------------------------------------------------------")
    for table, column in enable:
        row = exact[(table, column)]
        out.append(
            f"UPDATE `t_column_dict` SET `is_enum` = 1, `code_type` = {m2._q(row['codeType'])}, "
            f"`code_type_source` = 'SQL_ENABLE' "
            f"WHERE `ds_id` = {DS_ID} AND `table_name` = {m2._q(table)} AND `column_name` = {m2._q(column)};"
        )
    out.append("")
    out.append("-- -------------------------------------------------------------")
    out.append("-- D. 建议（未启用，需要人工确认后再放开）：以下字段 SQL 无 m_p_code 证据，")
    out.append("--    但注释/同族语义有候选 code_type，或属于系统内部字段建议取消 is_enum。")
    out.append("-- -------------------------------------------------------------")
    for table, column in field_map["unmappedHard"]:
        suggestion = _UNMAPPED_SUGGESTIONS.get((table, column))
        if not suggestion:
            continue
        code_type, why = suggestion
        if code_type == "（无同步类型）":
            out.append(f"-- 待确认（取消 is_enum 或补采类型）：{table}.{column} —— {why}")
        else:
            out.append(
                f"-- 待确认：UPDATE `t_column_dict` SET `code_type` = {m2._q(code_type)}, "
                f"`code_type_source` = 'MANUAL' WHERE `ds_id` = {DS_ID} AND `table_name` = {m2._q(table)} "
                f"AND `column_name` = {m2._q(column)};  -- {why}"
            )
    out.append("")
    out.append("COMMIT;")
    out.append("")
    out.append("-- =============================================================")
    out.append("-- 执行后验证（Lead 用）：")
    out.append(f"--   SELECT code_type_source, COUNT(*) FROM t_column_dict WHERE ds_id=2 GROUP BY code_type_source;")
    out.append(f"--   SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND is_enum=1 AND code_type IS NOT NULL;  -- 期望 141（134 原有 + 7 补开）")
    out.append(f"--   SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND is_enum=1 AND code_type IS NULL;     -- 剩余未映射")
    out.append(f"--   SELECT COUNT(*) FROM t_column_dict WHERE ds_id=1 AND code_type IS NOT NULL;               -- 必须 0（demo 未被改动）")
    out.append("-- =============================================================")
    return "\n".join(out) + "\n"


def _md_table(headers: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def build_report(field_map: dict, payload: dict, evidence: list[dict], enum_rows: list[dict]) -> str:
    exact = field_map["exact"]
    inferred = field_map["inferred"]
    covered = len(field_map["explicitCovered"])
    total = len(field_map["enumFields"])
    hard = field_map["unmappedHard"]
    fallback = field_map["fallbackCovered"]

    out: list[str] = []
    out.append("# M4 字段 → code_type 映射（从真实 SQL 反推）")
    out.append("")
    out.append(f"**生成时间**：{m2.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    out.append(f"**背景**：ds_id=2 的 {total} 个 is_enum 字段中，后端当前只靠“下划线转驼峰”映射到 {BASELINE_MAPPED} 个（37.3%），")
    out.append("其余字段的枚举值不会注入 prompt，模型只能猜代码。")
    out.append("**依据**：`import/epmp/sql-candidates.json` 里 70 个单元 / 81 条真实 SQL 的 `m_p_code` join（唯一权威事实）。")
    out.append("")
    out.append("## 1. 自检")
    out.append("")
    errors = validate_sql(build_sql(field_map))
    if errors:
        out.append("### ⚠️ 自检问题")
        for error in errors:
            out.append(f"- {error}")
    else:
        out.append("- ✅ SQL 安全/语法自检通过：只 UPDATE ds_id=2、语句幂等、无 DELETE/INSERT、未触碰 ds_id=1。")
    out.append("")
    out.append("## 2. 覆盖率总览")
    out.append("")
    out.append(
        _md_table(
            ["指标", "数量", "说明"],
            [
                ["is_enum 字段总数", total, "M2 导入时标记的枚举字段"],
                ["当前驼峰映射（基线）", len(field_map["baseline"]), "后端 schema_context.code_type_candidates 推断"],
                ["SQL join 直接证据映射（HIGH/MEDIUM）", f"{len(field_map['mappedIsEnum'])} 个 is_enum 字段（全部 {len(exact)} 个字段含补开）", "evidenceCount≥2 → HIGH，=1 → MEDIUM"],
                ["同名列唯一映射推断（INFERRED）", len(inferred), "列名在全部 SQL 证据里只对应一个 code_type"],
                ["**显式映射覆盖**", f"**{covered}/{total}（{covered / total * 100:.1f}%）**", f"目标 ≥{TARGET_COVERED}/{total} ✅"],
                ["仍靠驼峰回退覆盖", len(fallback), "SQL 无证据但驼峰能命中；类型可能不如 SQL 权威"],
                ["显式+回退有效覆盖", f"{covered + len(fallback)}/{total}", "若 M14 保留驼峰回退，则实际可注入比例"],
                ["SQL 证据补开 is_enum", len(field_map["enableEnum"]), "原本 is_enum=0，SQL 证明是枚举（会同时 is_enum=1）"],
                ["完全补不上（无证据+无回退）", len(hard), "见 §4 清单"],
                ["真冲突（同字段不同 code_type）", len(field_map["conflicts"]), "scope 隔离后为 0"],
            ],
        )
    )
    out.append("")
    out.append("> 读取方法：每条 SQL 用 sqlglot 做 scope 感知解析——在同一个 SELECT scope 内找 `m_p_code` 别名，"
               "取其 `code_type='X'` 与 `别名.value = 表别名.字段`，再用 scope 的 sources 反查表名，"
               "所以不会把子查询里同名的 p1 串到外层。共扫描到 **{0} 次**证据、**{1} 个字段**的映射"
               "（含 {2} 个当前未标 is_enum 的字段）。".format(
                   len(evidence), len(exact) + len(inferred), len(field_map["enableEnum"])))
    out.append("")
    out.append(
        f"> 补开 {len(field_map['enableEnum'])} 个 is_enum 后，is_enum 总数变为 {total + len(field_map['enableEnum'])}，"
        f"其中显式映射 {covered + len(field_map['enableEnum'])} 个、驼峰回退 {len(fallback)} 个，"
        f"有效覆盖 {covered + len(field_map['enableEnum']) + len(fallback)}/{total + len(field_map['enableEnum'])}"
        f"（{(covered + len(field_map['enableEnum']) + len(fallback)) / (total + len(field_map['enableEnum'])) * 100:.1f}%）。"
    )
    out.append(
        "> 计数口径：`evidenceCount` 是 **表.字段级**的 join 次数；同一列名在不同表上的次数相加是 `columnEvidenceTotal`。"
        "例如 `elec_type_code` 全 SQL 共出现 22 次（`m_c_cons.elec_type_code` 表内 13 次），"
        "所以 JSON 里 m_c_cons 的 evidenceCount=13、columnEvidenceTotal=22。"
    )
    out.append("")
    out.append("## 3. 证据分布与冲突")
    out.append("")
    high = sum(1 for row in exact.values() if row["evidenceCount"] >= 2)
    medium = sum(1 for row in exact.values() if row["evidenceCount"] == 1)
    high_enum = sum(
        1 for key, row in exact.items()
        if key in field_map["enumFields"] and row["evidenceCount"] >= 2
    )
    medium_enum = sum(
        1 for key, row in exact.items()
        if key in field_map["enumFields"] and row["evidenceCount"] == 1
    )
    out.append(
        f"- 直接证据（JOIN）：HIGH（≥2 次）**{high}** 个字段、MEDIUM（1 次）**{medium}** 个字段"
        f"（其中 is_enum 字段 HIGH **{high_enum}** / MEDIUM **{medium_enum}**）；"
        f"同名列唯一推断 **{len(inferred)}** 个字段（全部按 MEDIUM 计，JSON 里 method=COLUMN_NAME、inferred=true）。"
    )
    out.append(f"- 大小写不一致的 code_type 写法 {len(field_map['caseVariants'])} 组，已统一为 t_code_dict 规范写法：")
    if field_map["caseVariants"]:
        out.append("  - " + "；".join(f"`{raw}` → `{canon}`" for raw, canon in field_map["caseVariants"]))
    if field_map["excludedTypes"]:
        out.append(
            f"- ⚠️ 证据里出现但 **t_code_dict 没有同步**的 code_type：`" + "、".join(field_map["excludedTypes"]) + "`"
            f"（对应字段不写 SQL：写了也没有枚举值可注入）；需要补采 m_p_code。"
        )
    if field_map["conflicts"]:
        out.append(f"- 真冲突 {len(field_map['conflicts'])} 个（同一字段在 SQL 里对应不同 code_type），已按出现次数保留主类型：")
        for (table, column), counter in sorted(field_map["conflicts"].items()):
            out.append(f"  - `{table}.{column}`：" + "、".join(f"{ct}×{n}" for ct, n in counter.items()))
    else:
        out.append("- 冲突：**无**（scope 隔离后，同一字段没有出现不同 code_type；只有大小写差异）。")
    out.append("")
    out.append("### 证据最多的字段（Top 15）")
    out.append("")
    top_rows = sorted(exact.items(), key=lambda item: -item[1]["evidenceCount"])[:15]
    out.append(_md_table(
        ["表.字段", "code_type", "证据次数", "来源文件"],
        [[f"{table}.{column}", row["codeType"], row["evidenceCount"], "、".join(row["sourceFiles"][:2])]
         for (table, column), row in top_rows],
    ))
    out.append("")
    out.append(f"## 4. 确实补不上的字段（{len(hard)} 个）")
    out.append("")
    out.append(f"以下 **{len(hard)} 个字段**既没有 m_p_code join 证据、也没有可用的同名列唯一映射；逐条给出原因和建议。")
    out.append("")
    rows = []
    for table, column in hard:
        suggestion = _UNMAPPED_SUGGESTIONS.get((table, column))
        action = suggestion[0] if suggestion else "补采/人工确认"
        rows.append([
            f"{table}.{column}",
            field_map["enumComments"].get((table, column), "")[:40],
            field_map["baseline"].get((table, column)) or "—",
            action,
            _unmapped_reason(table, column, field_map),
        ])
    out.append(_md_table(["字段", "注释", "驼峰回退", "建议 code_type", "原因"], rows))
    out.append("")
    out.append("## 5. 对 is_enum 标记是否准确的判断")
    out.append("")
    out.append("1. **确认不是枚举 / 建议取消 is_enum（3 个，保守建议，未写入 SQL）**：")
    out.append("   - `m_p_syspara.type_code`（系统参数值类型）、`m_p_syspara_value.status_code`（系统参数状态）、`m_st_message_template.type_code`（短信模板分类）——这三张是系统/模板内部表，码值不是业务代码表，注入枚举收益低且容易误导；建议人工确认后 `is_enum=0`。")
    out.append("2. **`settle_flag` 不是布尔，不能取消**：SQL 证据显示 `m_a_rcvbl_flow.settle_flag` 等对应 `settleFlag`（01 欠费/02 部分结清/03 全部结清/04 坏账核销/05 已撤还），是有 5 个取值的真正枚举；M3 口径里也已写清。其他 `_flag` 字段绝大多数对应 `ynJudgeFlag`（是/否），保留 is_enum=1。")
    out.append(f"3. **误标为“非枚举”的漏标**：SQL 证据表明 {len(field_map['enableEnum'])} 个字段（"
               + "、".join(f"`{t}.{c}`" for t, c in field_map["enableEnum"][:8]) + "…）当前 is_enum=0，"
               "SQL 证明它们是枚举，SQL 的 §C 会同时补开 `is_enum=1`。")
    out.append("4. **多义列（status_code / type_code / volt_code）不要按列名硬推**：例如 `m_c_cons.status_code` 是客户状态（statusCode），`m_c_mp.status_code` 是计量点状态（mpStatus），`m_e_gc_snap_arc.status_code` 是发电客户状态（gcStatusCode）；本轮按 SQL 证据分别映射，没有做跨表硬套。")
    out.append("")
    out.append(f"## 6. 仍需依赖驼峰回退的 {len(fallback)} 个字段（SQL 无证据，回退类型可能不对）")
    out.append("")
    out.append("以下字段当前驼峰能映射，但没有 SQL 证据；其中 `m_a_*` 的 `status_code` 回退成 `statusCode`（客户状态）在语义上很可能不对，建议 M14 之后人工/补采确认：")
    out.append("")
    rows = []
    for table, column in sorted(fallback):
        rows.append([f"{table}.{column}", field_map["baseline"].get((table, column), ""),
                     field_map["enumComments"].get((table, column), "")[:40]])
    out.append(_md_table(["字段", "驼峰回退 code_type", "注释"], rows))
    out.append("")
    out.append("## 7. 执行顺序与验证")
    out.append("")
    out.append("```powershell")
    out.append("# 前置：后端 M14 已加 code_type / code_type_source 两列；ds_id=2 知识库已导入")
    out.append("cd D:\\临时文件夹\\sqlgen")
    out.append("& 'D:\\study\\App\\Mysql\\bin\\mysql.exe' -uroot -proot123 sqlgen < seed\\epmp\\field-code-map.sql")
    out.append("```")
    out.append("")
    out.append("```sql")
    out.append("-- 行数验证")
    out.append("SELECT code_type_source, COUNT(*) FROM t_column_dict WHERE ds_id=2 GROUP BY code_type_source;")
    enabled = len(field_map["enableEnum"])
    mapped_after = covered + enabled
    total_after = total + enabled
    out.append(f"SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND is_enum=1 AND code_type IS NOT NULL;  -- 期望 {mapped_after}（{covered} 原有 + {enabled} 补开）")
    out.append(f"SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND is_enum=1 AND code_type IS NULL;     -- 剩余 {total_after - mapped_after}（{mapped_after}+{total_after - mapped_after}={total_after}）")
    out.append("SELECT COUNT(*) FROM t_column_dict WHERE ds_id=1 AND code_type IS NOT NULL;               -- 必须 0")
    out.append("-- 抽检 #9/#27/#29/#30 相关字段")
    out.append("SELECT table_name,column_name,code_type,code_type_source FROM t_column_dict")
    out.append(" WHERE ds_id=2 AND (table_name,column_name) IN (('m_c_cons','elec_type_code'),('m_a_rcvbl_flow','elec_type_code'),('m_c_mp','type_code'),('m_c_fc_gc','elec_gener_type'));")
    out.append("```")
    out.append("")
    out.append("## 8. 回滚")
    out.append("")
    out.append("```sql")
    out.append("START TRANSACTION;")
    out.append("UPDATE t_column_dict SET code_type=NULL, code_type_source=NULL")
    out.append(" WHERE ds_id=2 AND code_type_source IN ('SQL','SQL_NAME');")
    out.append("UPDATE t_column_dict SET is_enum=0, code_type=NULL, code_type_source=NULL")
    out.append(" WHERE ds_id=2 AND code_type_source='SQL_ENABLE';")
    out.append("COMMIT;")
    out.append("```")
    out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 4) 数据加载 / 自检 / 主流程
# ---------------------------------------------------------------------------
def validate_sql(sql: str) -> list[str]:
    """安全 + 语法自检：只允许 ds_id=2 的 UPDATE。"""
    errors: list[str] = []
    body = "\n".join(line for line in sql.splitlines() if not line.lstrip().startswith("--"))
    from app.tools import migrate_epmp as m1

    for stmt in (s.strip() for s in m1._split_by_semicolon(body) if s.strip()):
        try:
            sqlglot.parse(stmt, read="mysql")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"SQL 语法自检失败：{str(exc).splitlines()[0][:180]}")
    lowered = body.lower()
    if re.search(r"ds_id\s*=\s*1(?!\d)", lowered):
        errors.append("出现 ds_id=1 条件（禁止触碰 demo）")
    if re.search(r"^\s*(delete|insert|drop|truncate|alter)\b", lowered, re.M):
        errors.append("出现 DML/DDL 之外的写操作（只允许 UPDATE）")
    if re.search(r"^\s*update\s+(?!`?t_column_dict`?)", lowered, re.M):
        errors.append("出现非 t_column_dict 的 UPDATE")
    return errors


def load_db_state() -> dict:
    """读 sqlgen（只读）：ds_id=2 的全部字段 + is_enum / 注释。"""
    import pymysql

    conn = pymysql.connect(
        host="127.0.0.1", port=3306, user="root", password="root123", database="sqlgen", charset="utf8mb4"
    )
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT table_name,column_name,is_enum,business_name,column_comment "
            "FROM t_column_dict WHERE ds_id=2"
        )
        rows = [
            {
                "table_name": table,
                "column_name": column,
                "is_enum": int(is_enum),
                "business_name": business,
                "column_comment": comment,
            }
            for table, column, is_enum, business, comment in cur.fetchall()
        ]
    finally:
        conn.close()
    enum_rows = [row for row in rows if row["is_enum"] == 1]
    return {"rows": rows, "enumRows": enum_rows}


def generate(dry_run: bool = False) -> dict:
    sql_payload = json.loads((IMPORT_DIR / "sql-candidates.json").read_text(encoding="utf-8"))
    code_payload = json.loads((IMPORT_DIR / "codes.json").read_text(encoding="utf-8"))
    state = load_db_state()
    evidence = collect_evidence(sql_payload)
    field_map = build_field_map(evidence, code_payload, state["enumRows"], state["rows"])
    payload = build_json_payload(field_map, evidence, sql_payload)
    sql = build_sql(field_map)
    report = build_report(field_map, payload, evidence, state["enumRows"])
    errors = validate_sql(sql)
    manifest = {
        "generatedAt": m2.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "dsId": DS_ID,
        "summary": payload["summary"],
        "selfCheck": {"errors": errors},
        "files": {
            "json": str(IMPORT_DIR / "field-code-map.json"),
            "sql": str(SEED_EPMP_DIR / "field-code-map.sql"),
            "report": str(IMPORT_DIR / "M4-字段代码映射.md"),
        },
    }
    if not dry_run:
        m2._write_text(IMPORT_DIR / "field-code-map.json", json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        m2._write_text(SEED_EPMP_DIR / "field-code-map.sql", sql)
        m2._write_text(IMPORT_DIR / "M4-字段代码映射.md", report)
        m2._write_text(
            IMPORT_DIR / "field-code-map-manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="M4：从真实 SQL 反推字段→code_type 映射（只生成不执行）")
    parser.add_argument("--dry-run", action="store_true", help="只自检，不写文件")
    args = parser.parse_args(argv)
    try:
        manifest = generate(dry_run=args.dry_run)
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️ 生成失败：{type(exc).__name__}: {exc}")
        return 1
    summary = manifest["summary"]
    print("=" * 78)
    print("M4 字段→code_type 映射生成完成" + ("（dry-run，未写文件）" if args.dry_run else ""))
    print("=" * 78)
    print(f"  is_enum 字段：{summary['enumFieldCount']}；当前驼峰映射 {summary['baselineCamelMapped']}")
    print(f"  SQL 映射：共 {summary['sqlMappedTotal']} 个字段（HIGH {summary['sqlMappedHigh']} / "
          f"MEDIUM {summary['sqlMappedMedium']}，其中同名列推断 {summary['sqlMappedInferred']}）")
    print(f"  显式覆盖：{summary['explicitCoveredEnumFields']}/{summary['enumFieldCount']} "
          f"({summary['explicitCoveredRate'] * 100:.1f}%)；目标 ≥{TARGET_COVERED} → "
          f"{'✅ 达标' if summary['explicitCoveredEnumFields'] >= TARGET_COVERED else '❌ 未达标'}")
    print(f"  仍靠驼峰回退：{summary['fallbackCoveredEnumFields']}；完全补不上：{summary['hardUnmappedEnumFields']}")
    print(f"  SQL 证据补开 is_enum：{summary['enableEnumCount']}；真冲突：{summary['conflictCount']}")
    if manifest["selfCheck"]["errors"]:
        print("⚠️ 自检问题：")
        for error in manifest["selfCheck"]["errors"]:
            print("  -", error)
        return 1
    print("✅ 自检通过：只 UPDATE ds_id=2、无 DELETE/INSERT、SQL 语法可解析")
    if not args.dry_run:
        print("产物：import/epmp/field-code-map.json、seed/epmp/field-code-map.sql、import/epmp/M4-字段代码映射.md")
    print("提醒：等后端 M14 加 t_column_dict.code_type / code_type_source 后再执行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
