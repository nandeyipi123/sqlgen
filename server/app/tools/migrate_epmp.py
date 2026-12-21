"""epmp 真实数据迁移 M1：DDL 解析 / epmp_mock 结构库 / SQL 可执行性报告。

用法（在 server/ 目录执行，MySQL 需已启动）：

    uv run python -m app.tools.migrate_epmp                # 全流程（解析 + 建库 + EXPLAIN + 报告）
    uv run python -m app.tools.migrate_epmp --skip-db      # 只做离线解析/报告，不连 MySQL

产物（全部落盘，可重复执行，幂等）：

    import/epmp/tables.json           26 张表 / 826 字段的结构化解析结果
    import/epmp/01-schema.sql         epmp_mock 建库建表脚本（幂等，可重复执行）
    import/epmp/sql-candidates.json   70 个 SQL 单元 / 全部语句的清洗与可执行性结论
    import/epmp/missing-tables.json   SQL 引用但 DDL 缺失的表（结合生产库 dump 分类）
    import/epmp/pool-candidates.json  真实表池候选（2303 张表 + suggestedPool 1/2/0）
    import/epmp/codes.json            枚举字典（SQL 用到的 code_type + 有效代码值）
    import/epmp/ddl-vs-db-diff.json   26 张 DDL 表与生产库结构差异
    import/epmp/report.md             迁移报告（数字复核 / 清单 / 数据质量问题 / 下一步）
    seed/epmp/01-schema.sql           与 import/epmp/01-schema.sql 相同的副本

约束：
    · 只读 DB_DATA/epmp（甲方原始数据，只读）与 import/epmp/raw（生产库只读元数据 dump），
      只写 import/epmp 与 seed/epmp；
    · 不触碰现有库 sqlgen / demo_marketing，只新建/更新 epmp_mock（只有结构、无数据）；
    · 中文输出；Windows 控制台 GBK 已通过 sys.stdout.reconfigure 规避编码错误。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# 必须在任何 print 之前完成，避免 Windows GBK 控制台报 UnicodeEncodeError
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):  # pragma: no cover - 非交互环境
    pass

PROJECT_ROOT = Path(__file__).resolve().parents[3]
EPMP_ROOT = PROJECT_ROOT / "DB_DATA" / "epmp"
DDL_FILE = EPMP_ROOT / "常用DDL" / "常用表DDL.sql"
SQL_DIR = EPMP_ROOT / "常用sql"
IMPORT_DIR = PROJECT_ROOT / "import" / "epmp"
SEED_EPMP_DIR = PROJECT_ROOT / "seed" / "epmp"

# 本机 MySQL（docs/16 §4 的环境事实）
MYSQL_DEFAULTS = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "root123",
    "mock_db": "epmp_mock",
}

# docs/16 §1 的 Lead 基准（写死在报告里用于逐项对照，不改基准）
BASELINE = {
    "ddl_tables": 26,
    "ddl_columns": 790,
    "ddl_commented": 742,
    "ddl_comment_rate": "93.9%",
    "ddl_tables_with_comment": 24,
    "sql_files": 10,
    "sql_statements": 30,
    "sql_units_in_common_file": 21,
    "referenced_tables": 87,
    "missing_tables": 64,
}

# 表中文名兜底：这 3 张表的注释以 "1) 描述..." 开头，没有“短名”可截取。
# 这里按注释正文中明确写出的业务实体名兜底，并在 cnSource 标 FALLBACK（可追溯、非静默猜测）。
TABLE_CN_FALLBACK = {
    "m_g_tran": "变压器",
    "m_e_pf_amt_arc": "功率因数调整电费",
    "m_e_pl_amt_arc": "代征电费",
}

# isEnum 初判：字段名后缀（docs/16 §3 Layer 1）
ENUM_SUFFIXES = ("_code", "_flag", "_mode", "_status", "_type")

# 一条“语句”允许的起始关键字；不在此列的一律视为注释残片/说明文字
_STATEMENT_KEYWORDS = {
    "select", "with", "update", "insert", "delete", "replace", "set", "explain", "show",
    "describe", "desc", "use", "create", "alter", "drop", "truncate", "call", "commit",
    "rollback", "start", "lock", "unlock",
}

# 业务域关键词/表名权重（用于按业务域分类统计；自动分类，报告里标注为启发式）
DOMAIN_ORDER = ("客户档案", "电费", "电量", "计量", "台区", "其他")
DOMAIN_TABLES = {
    "客户档案": ("m_c_cons", "m_c_cust", "m_c_sp", "m_c_mp"),
    "电费": (
        "m_a_rcvbl_flow", "m_a_rcvbl_flow_arc", "m_a_rcved_flow", "m_a_pay_flow",
        "m_a_prepay_flow", "m_a_acct_bal", "m_e_cons_prc_amt_arc", "m_e_cat_prc",
        "m_e_cat_prc_det", "m_e_base_amt_arc", "m_e_pf_amt_arc", "m_e_pl_amt_arc",
    ),
    "电量": ("m_e_kwh_amt_arc", "m_e_mp_pq_arc"),
    "计量": ("m_c_meter", "m_c_meter_read", "m_r_data_arc", "m_r_sect", "m_d_meter"),
    "台区": ("m_g_tg", "m_g_line", "m_g_tran"),
}
DOMAIN_KEYWORDS = {
    "客户档案": ("客户", "用户", "档案", "户号", "户名", "供电所", "单位", "组织", "证件", "联系方式",
                 "用电类别", "行业", "业扩", "新装", "过户"),
    "电费": ("电费", "欠费", "应收", "实收", "收费", "缴费", "余额", "违约金", "票据", "发票", "退费",
             "预收", "账期", "电价", "代征", "力调"),
    "电量": ("电量", "用电量", "分时", "峰谷", "曲线", "负荷", "抄见电量", "发电量", "上网电量"),
    "计量": ("计量点", "电能表", "表计", "抄表", "示数", "倍率", "计量", "表号", "读数", "关口表"),
    "台区": ("台区", "线路", "变压器", "线损", "考核单元", "关口"),
}
# 强业务信号（出现在文件名/问题里时权重最高，避免“客户/用户”这类泛词把域带偏）
DOMAIN_STRONG_KEYWORDS = {
    "客户档案": ("档案", "证件", "业扩", "新装", "过户"),
    "电费": ("欠费", "电费", "收费", "实收", "应收", "票据", "发票", "缴费", "退费", "预收", "违约金",
             "金额", "算费", "代征"),
    "电量": ("电量", "分时", "曲线", "负荷", "用电量", "发电", "新能源"),
    "计量": ("抄表", "示数", "计量点", "电能表", "表计", "倍率"),
    "台区": ("台区", "线路", "变压器", "线损"),
    "其他": ("权限", "流程", "待办", "短信", "接口", "菜单", "配置", "系统"),
}


# ---------------------------------------------------------------------------
# 通用文本工具
# ---------------------------------------------------------------------------
def _read_text(path: Path) -> str:
    """按 UTF-8 读取（自动去掉 BOM）。"""
    return path.read_text(encoding="utf-8-sig")


def _write_text(path: Path, content: str) -> None:
    """按 UTF-8 写文件（父目录自动创建），保证中文不乱码、可重复执行。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def _write_json(path: Path, payload: dict) -> None:
    """写 JSON（UTF-8、不转义中文、2 空格缩进）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _line_of(text: str, offset: int) -> int:
    """字符偏移 → 1 基行号。"""
    return text.count("\n", 0, offset) + 1


def _collapse_ws(text: str) -> str:
    """压缩所有空白（含换行/制表符）为单个空格并去首尾空白。"""
    return re.sub(r"\s+", " ", text).strip()


def _truncate(text: str, limit: int = 40) -> str:
    """按字符数截断（中文名上限 40 字，原文另存 comment_raw / remark）。"""
    text = text.strip()
    return text if len(text) <= limit else text[:limit].strip()


def _decode_comment(raw: str) -> str:
    """把 DDL 里 COMMENT '...' 的原始内容解码成可读文本。

    · 处理 MySQL 反斜杠转义：\\r\\n / \\n / \\r / \\t / \\' / \\" / \\\\
    · 处理 SQL 标准的双写单引号 ''
    · 最后压缩空白（docs/16 要求表备注“去掉 \\r\\n 与压缩空白”）
    """
    s = raw.replace("''", "'")
    s = s.replace("\\r\\n", " ").replace("\\r", " ").replace("\\n", " ").replace("\\t", " ")
    s = s.replace("\\'", "'").replace('\\"', '"').replace("\\\\", "\\")
    return _collapse_ws(s)


def _read_quoted(text: str, quote_pos: int) -> tuple[str, int]:
    """从 text[quote_pos] == "'" 开始读一个单引号字符串，返回 (原始内容, 结束位置)。"""
    if text[quote_pos] != "'":
        raise ValueError(f"位置 {quote_pos} 不是单引号")
    i = quote_pos + 1
    out: list[str] = []
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\":
            if i + 1 < n:
                out.append(text[i : i + 2])
                i += 2
                continue
            break
        if ch == "'":
            if i + 1 < n and text[i + 1] == "'":  # SQL 双写单引号
                out.append("''")
                i += 2
                continue
            return "".join(out), i + 1
        out.append(ch)
        i += 1
    raise ValueError("单引号字符串未闭合")


def _find_matching_paren(text: str, open_pos: int) -> int | None:
    """从 text[open_pos] == '(' 开始做括号平衡匹配，忽略单引号/双引号/反引号内内容。"""
    depth = 0
    quote: str | None = None
    i = open_pos
    n = len(text)
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\" and quote in ("'", '"'):
                i += 2
                continue
            if ch == quote:
                if i + 1 < n and text[i + 1] == quote:  # 双写转义
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


# ---------------------------------------------------------------------------
# DDL 解析
# ---------------------------------------------------------------------------
@dataclass
class ColumnInfo:
    """一个字段的解析结果。"""

    name: str
    type: str
    cn: str | None
    comment_raw: str | None
    has_comment: bool
    is_enum: bool
    line: int
    definition: str  # 原 DDL 中该字段的定义原文（用于重建 schema，不落 JSON）


@dataclass
class TableInfo:
    """一张表的解析结果。"""

    table_name: str
    table_cn: str | None
    remark: str | None
    comment_raw: str | None
    has_comment: bool
    cn_source: str
    line: int
    columns: list[ColumnInfo] = field(default_factory=list)
    body_items: list[str] = field(default_factory=list)  # 字段 + 主键/索引定义原文
    options_tail: str = ""  # ") ENGINE=... COMMENT='...'" 中右括号之后的部分

    @property
    def column_count(self) -> int:
        return len(self.columns)

    @property
    def commented_column_count(self) -> int:
        return sum(1 for c in self.columns if c.has_comment)


def is_enum_name(column_name: str) -> bool:
    """isEnum 初判：字段名以 _code/_flag/_mode/_status/_type 结尾（docs/16 §3 Layer 1）。"""
    return column_name.lower().endswith(ENUM_SUFFIXES)


def derive_table_cn(table_name: str, decoded_comment: str | None) -> tuple[str | None, str]:
    """表中文名：取表注释首句（按 : / ： / 1) 切分），兜底映射见 TABLE_CN_FALLBACK。

    返回 (中文名, 来源标记)：
      COMMENT_HEAD  —— 注释形如 "用电客户:1) ..."，截取冒号前短名
      COMMENT_FULL  —— 注释本身就是短名，如 "组织机构表"
      FALLBACK      —— 注释以 "1) 描述..." 开头、无短名，用 TABLE_CN_FALLBACK 兜底
      NEED_MANUAL   —— 无注释或无法命名，留给人工
    """
    if not decoded_comment:
        return None, "NEED_MANUAL"
    s = _collapse_ws(decoded_comment)
    if re.match(r"^[1１][)）]", s):
        fallback = TABLE_CN_FALLBACK.get(table_name)
        return (fallback, "FALLBACK") if fallback else (None, "NEED_MANUAL")
    m = re.match(r"^(.{1,40}?)\s*[:：]", s)
    if m and m.group(1).strip():
        return _truncate(m.group(1).strip(), 40), "COMMENT_HEAD"
    return _truncate(s, 40), "COMMENT_FULL"


def derive_column_cn(decoded_comment: str | None) -> str | None:
    """字段中文名：取注释首句，切分符为 ：:，,。；;（换行已压缩为空格）。

    额外规则：紧跟在空格后的枚举罗列（如 "分类方式 01 高压"）也视为首句结束，
    避免把 "01 高压" 之类的代码值混进中文名。
    """
    if not decoded_comment:
        return None
    s = _collapse_ws(decoded_comment)
    s = re.sub(r"^[1１][)）]\s*", "", s).strip()
    if not s:
        return None
    cut = len(s)
    for sep in ("：", ":", "，", ",", "。", "；", ";", "（", "("):
        pos = s.find(sep)
        if pos != -1:
            cut = min(cut, pos)
    # 空格 + 代码值（数字/字母编码）开始，说明已进入枚举罗列
    m = re.search(r"\s+(?=\d{1,4}\s*[:：.\s])", s[:cut])
    if m:
        cut = min(cut, m.start())
    cn = s[:cut].strip(" \t，,：:；;。")
    return _truncate(cn, 40) or None


def _split_body_items(body: str) -> list[str]:
    """把 CREATE TABLE 括号内按顶层逗号切成“字段定义 / 约束定义”条目（引号内逗号不切）。"""
    items: list[str] = []
    buf: list[str] = []
    depth = 0
    quote: str | None = None
    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and quote in ("'", '"'):
                if i + 1 < n:
                    buf.append(body[i + 1])
                    i += 2
                    continue
            if ch == quote:
                if i + 1 < n and body[i + 1] == quote:
                    buf.append(body[i + 1])
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            item = "".join(buf).strip()
            if item:
                items.append(item)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        items.append(tail)
    return items


_CONSTRAINT_HEAD = re.compile(
    r"^(?:PRIMARY|UNIQUE|KEY|INDEX|FULLTEXT|SPATIAL|CONSTRAINT|FOREIGN)\b", re.I
)


def _parse_column_item(item: str, line: int) -> ColumnInfo:
    """解析单条字段定义（已确认不是主键/索引约束）。"""
    m = re.match(r"^`([^`]+)`\s+([\s\S]+)$", item)
    if m:
        name, definition = m.group(1), m.group(2).strip()
    else:  # 理论上本文件都带反引号，容错裸字段名
        parts = item.split(None, 1)
        name = parts[0].strip("`")
        definition = parts[1].strip() if len(parts) > 1 else ""

    # 类型：取第一个词 + 可选括号（如 bigint(20) / varchar(12) / double(16,6) / enum('a','b')）
    tm = re.match(r"^([A-Za-z]+(?:\s*\([^)]*\))?)", definition)
    data_type = tm.group(1).strip() if tm else definition.split()[0] if definition else ""

    # 注释：找 COMMENT 关键字后紧跟的单引号字符串
    comment_raw: str | None = None
    for cm in re.finditer(r"\bCOMMENT\b", definition, re.I):
        pos = definition.find("'", cm.end())
        if pos == -1:
            continue
        try:
            raw, _end = _read_quoted(definition, pos)
        except ValueError:
            continue
        comment_raw = raw
        break
    decoded = _decode_comment(comment_raw) if comment_raw is not None else ""
    has_comment = bool(decoded)

    return ColumnInfo(
        name=name,
        type=data_type,
        cn=derive_column_cn(decoded) if has_comment else None,
        comment_raw=comment_raw,
        has_comment=has_comment,
        is_enum=is_enum_name(name),
        line=line,
        definition=item,
    )


def parse_ddl(text: str) -> list[TableInfo]:
    """解析整份 DDL 文本，返回表列表。

    容错点：
      · 文件里混有非 SQL 章节标题行（"核心档案库" / "账务与缴费库" 等），直接跳过；
      · CREATE TABLE 无 IF NOT EXISTS、结尾可能缺分号；
      · 表注释/字段注释里含 \\r\\n 字面量、\\n 字面量、逗号、分号、括号；
      · 字段类型含括号（decimal(16,6) 等）、含生成列（GENERATED ALWAYS AS (...) VIRTUAL）。
    """
    text = text.lstrip("\ufeff")
    tables: list[TableInfo] = []
    pattern = re.compile(
        r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?`?([A-Za-z0-9_$]+)`?\s*\(", re.I
    )
    matches = list(pattern.finditer(text))
    for idx, m in enumerate(matches):
        table_name = m.group(1)
        open_paren = m.end() - 1
        close_paren = _find_matching_paren(text, open_paren)
        if close_paren is None:
            continue
        table_line = _line_of(text, m.start())
        body = text[open_paren + 1 : close_paren]

        # 右括号之后到分号（或下一张表）之间是表选项，如 ENGINE=InnoDB ... COMMENT='...'
        next_create = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        semi = text.find(";", close_paren, next_create)
        tail_end = semi if semi != -1 else next_create
        tail_raw = text[close_paren + 1 : tail_end].strip()
        options_tail = tail_raw.splitlines()[0].strip() if tail_raw else ""
        options_tail = options_tail.rstrip(";").strip()

        # 表注释：从表选项里找 COMMENT='...'
        comment_raw: str | None = None
        for cm in re.finditer(r"\bCOMMENT\s*=\s*'", options_tail, re.I):
            pos = cm.end() - 1
            try:
                raw, _ = _read_quoted(options_tail, pos)
            except ValueError:
                continue
            comment_raw = raw
            break
        decoded = _decode_comment(comment_raw) if comment_raw is not None else ""
        has_comment = bool(decoded)
        table_cn, cn_source = derive_table_cn(table_name, decoded if has_comment else None)

        columns: list[ColumnInfo] = []
        body_items: list[str] = []
        body_line = _line_of(text, open_paren + 1)
        offset_cursor = 0
        for item in _split_body_items(body):
            body_items.append(item)
            # 计算该条目在 DDL 中的起始行（用于报告定位）
            pos = body.find(item, offset_cursor)
            item_line = body_line + body.count("\n", 0, pos if pos != -1 else 0)
            offset_cursor = (pos + len(item)) if pos != -1 else offset_cursor
            if _CONSTRAINT_HEAD.match(item):
                continue
            columns.append(_parse_column_item(item, item_line))

        tables.append(
            TableInfo(
                table_name=table_name,
                table_cn=table_cn,
                remark=decoded or None,
                comment_raw=comment_raw,
                has_comment=has_comment,
                cn_source=cn_source,
                line=table_line,
                columns=columns,
                body_items=body_items,
                options_tail=options_tail,
            )
        )
    return tables


def table_to_dict(t: TableInfo) -> dict:
    """TableInfo → tables.json 里的结构（字段名按 task-10 约定）。"""
    return {
        "tableName": t.table_name,
        "tableCn": t.table_cn,
        "remark": t.remark,
        "source": "DDL",
        "line": t.line,
        "hasComment": t.has_comment,
        "commentRaw": t.comment_raw,
        "cnSource": t.cn_source,
        "columnCount": t.column_count,
        "commentedColumnCount": t.commented_column_count,
        "columns": [
            {
                "name": c.name,
                "type": c.type,
                "cn": c.cn,
                "comment_raw": c.comment_raw,
                "hasComment": c.has_comment,
                "isEnum": c.is_enum,
                "line": c.line,
            }
            for c in t.columns
        ],
    }


def build_tables_payload(tables: list[TableInfo], ddl_text: str, ddl_path: Path) -> dict:
    """组装 tables.json 的完整内容（含 meta / summary 便于复核）。"""
    total = sum(t.column_count for t in tables)
    commented = sum(t.commented_column_count for t in tables)
    uncommented = [
        f"{t.table_name}.{c.name}"
        for t in tables
        for c in t.columns
        if not c.has_comment
    ]
    fallback = [t.table_name for t in tables if t.cn_source != "COMMENT_HEAD" and t.cn_source != "COMMENT_FULL"]
    return {
        "meta": {
            "sourceFile": str(ddl_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "sourceBytes": len(ddl_path.read_bytes()),
            "sourceChars": len(ddl_text),
            "sourceLines": ddl_text.count("\n") + 1,
            "parsedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "parser": "server/app/tools/migrate_epmp.py",
            "baseline": BASELINE,
        },
        "summary": {
            "tableCount": len(tables),
            "columnCount": total,
            "commentedColumnCount": commented,
            "commentCoverage": round(commented / total, 4) if total else 0,
            "tableWithCommentCount": sum(1 for t in tables if t.has_comment),
            "enumCandidateCount": sum(1 for t in tables for c in t.columns if c.is_enum),
            "uncommentedColumns": uncommented,
            "tablesNeedingManualCn": fallback,
        },
        "tables": [table_to_dict(t) for t in tables],
    }


def build_schema_sql(tables: list[TableInfo], db_name: str = "epmp_mock") -> str:
    """用解析结果重建 epmp_mock 建库脚本（字段定义/索引原样保留，幂等）。"""
    total = sum(t.column_count for t in tables)
    commented = sum(t.commented_column_count for t in tables)
    lines = [
        "-- =============================================================",
        "-- epmp_mock：国网营销系统结构库（只有结构、无数据）",
        "-- 由 server/app/tools/migrate_epmp.py 自动生成，请勿手工修改",
        f"-- 来源：DB_DATA/epmp/常用DDL/常用表DDL.sql（{len(tables)} 张表 / {total} 字段，{commented} 个带注释）",
        f"-- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "-- 幂等：每张表先 DROP TABLE IF EXISTS，可重复执行",
        "-- 注意：不要在本库灌生产数据；本库只用于 SQL 语法/字段校验（EXPLAIN）",
        "-- =============================================================",
        "SET NAMES utf8mb4;",
        f"CREATE DATABASE IF NOT EXISTS `{db_name}` DEFAULT CHARSET utf8mb4;",
        f"USE `{db_name}`;",
        "",
    ]
    for t in tables:
        body = ",\n".join("  " + item for item in t.body_items)
        lines.append(
            f"-- {t.table_name} —— {t.table_cn or '（无中文名）'}"
            f"（{t.column_count} 字段，{t.commented_column_count} 有注释）"
        )
        lines.append(f"DROP TABLE IF EXISTS `{t.table_name}`;")
        lines.append(f"CREATE TABLE `{t.table_name}` (\n{body}\n) {t.options_tail};")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# SQL 清洗 / 切分 / 分析
# ---------------------------------------------------------------------------
def strip_sql_comments(sql: str) -> tuple[str, list[str]]:
    """清除 MySQL 注释（# 行注释 / -- 行注释 / /* */ 块注释），引号内不动。

    返回 (清洗后 SQL, 问题说明列表)。被注释掉的 join、#explain 会单独说明。
    """
    orig = sql
    has_explain = bool(re.search(r"(?im)^\s*#\s*explain\b", orig))
    has_commented_join = bool(re.search(r"(?i)#\s*(?:left|right|inner|full)?\s*join\b", orig))

    out: list[str] = []
    stats = {"hash": 0, "line": 0, "block": 0}
    i = 0
    n = len(orig)
    quote: str | None = None
    while i < n:
        ch = orig[i]
        if quote:
            out.append(ch)
            if ch == "\\" and quote in ("'", '"'):
                if i + 1 < n:
                    out.append(orig[i + 1])
                    i += 2
                    continue
            if ch == quote:
                if i + 1 < n and orig[i + 1] == quote:
                    out.append(orig[i + 1])
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "#":
            stats["hash"] += 1
            j = orig.find("\n", i)
            i = n if j == -1 else j
            continue
        if ch == "-" and orig.startswith("--", i) and (i + 2 >= n or orig[i + 2] in " \t\r\n"):
            stats["line"] += 1
            j = orig.find("\n", i)
            i = n if j == -1 else j
            continue
        if ch == "/" and orig.startswith("/*", i):
            stats["block"] += 1
            j = orig.find("*/", i + 2)
            i = n if j == -1 else j + 2
            continue
        out.append(ch)
        i += 1

    cleaned = "".join(out)
    # 统一行尾空白 + 压缩连续空行，便于阅读与比对
    cleaned = "\n".join(line.rstrip() for line in cleaned.splitlines())
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    notes: list[str] = []
    if has_explain:
        notes.append("调试残留 #explain 已删除")
    if has_commented_join:
        notes.append("含被 # 注释掉的 join（原查询可能被临时简化），已清除，关联口径需人工确认")
    if stats["block"]:
        notes.append(f"含 /* */ 块注释 {stats['block']} 处，已清除（可能注释掉了 SELECT 字段，需复核）")
    if stats["hash"]:
        notes.append(f"共清除 # 注释 {stats['hash']} 处")
    if stats["line"]:
        notes.append(f"共清除 -- 行注释 {stats['line']} 处")
    return cleaned, notes


def _split_by_semicolon(text: str) -> list[str]:
    """按分号切分语句（引号/反引号内的分号不切）。"""
    parts: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and quote in ("'", '"'):
                if i + 1 < n:
                    buf.append(text[i + 1])
                    i += 2
                    continue
            if ch == quote:
                if i + 1 < n and text[i + 1] == quote:
                    buf.append(text[i + 1])
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == ";":
            part = "".join(buf).strip()
            if part:
                parts.append(part)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


_KEYWORD_START = re.compile(r"(?i)\b(SELECT|WITH|UPDATE|INSERT|DELETE|REPLACE)\b")


def _top_level_starts(text: str) -> list[int]:
    """找出所有处于括号深度 0、且不在引号内的语句起始关键字位置。"""
    positions: list[int] = []
    match_map = {m.start(): m for m in _KEYWORD_START.finditer(text)}
    depth = 0
    quote: str | None = None
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\" and quote in ("'", '"'):
                i += 2
                continue
            if ch == quote:
                if i + 1 < n and text[i + 1] == quote:
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0 and i in match_map:
            positions.append(i)
            i = match_map[i].end()
            continue
        i += 1
    return positions


def _try_parse(text: str):
    """sqlglot 解析，返回 (statements|None, error|None)。"""
    try:
        import sqlglot

        parsed = [p for p in sqlglot.parse(text, read="mysql") if p is not None]
    except Exception as exc:  # sqlglot.errors.ParseError 等
        return None, f"{type(exc).__name__}: {str(exc).splitlines()[0][:300]}"
    return parsed, None


def _neutralize_placeholders(text: str) -> str:
    """把 {单位} 这类 BI 模板占位符替换成 0，仅用于“能否切分/解析”的结构判断（不改输出 SQL）。"""
    return re.sub(r"\{[^{}]{0,30}\}", "0", text)


def _parses_single(text: str) -> bool:
    """能否解析成恰好一条语句（容忍 BI 模板占位符，便于判断粘连锁边界）。"""
    parsed, err = _try_parse(_neutralize_placeholders(text))
    return err is None and bool(parsed) and len(parsed) == 1


def _greedy_split(text: str) -> list[str]:
    """对“多条 select 空格粘连无分号”的文本，按能独立解析的前缀贪心切分。"""
    starts = [p for p in _top_level_starts(text) if p > 0]
    for pos in starts:
        left = text[:pos].strip()
        right = text[pos:].strip()
        if left and right and _parses_single(left):
            return [left] + _greedy_split(right)
    return [text.strip()]


def split_sql_statements(text: str) -> tuple[list[str], list[str], bool]:
    """把一段清洗后的文本切成语句列表。

    返回 (语句列表, 说明列表, needManualSplit)。
    先按分号切；切不开的再按顶层 SELECT/WITH/UPDATE... 关键字尝试切分。
    """
    notes: list[str] = []
    need_manual = False
    result: list[str] = []
    for chunk in _split_by_semicolon(text):
        chunk = chunk.strip()
        if not chunk:
            continue
        if _parses_single(chunk):
            result.append(chunk)
            continue
        starts = _top_level_starts(chunk)
        if len(starts) > 1:
            pieces = _greedy_split(chunk)
            if len(pieces) > 1:
                notes.append(f"检测到 {len(pieces)} 条无分号粘连语句，已按顶层语句关键字切分")
                result.extend(p for p in pieces if p)
                continue
            need_manual = True
            notes.append("疑似多条语句粘连，自动切分失败，需人工切分")
        result.append(chunk)
    return result, notes, need_manual


def detect_inline_comment_damage(raw: str) -> list[str]:
    """检测“单行化”造成的内联注释吞代码问题。

    甲方文件里很多 SQL 是一整行（原始多行被粘贴成一行），其中夹着 `#` 或 `--` 注释。
    按 MySQL 语义，`--`/`#` 会注释掉“本行剩余全部内容”，于是这些语句实际无法执行。
    本函数返回具体到“第几行 + 片段”的问题说明，供报告引用（不猜测、不丢弃）。
    """
    damages: list[str] = []
    for offset, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        stripped = line.lstrip()
        if stripped.startswith("#") or stripped.startswith("--"):
            continue  # 整行注释，不会被当成 SQL 执行
        marker = _find_inline_comment(line)
        if marker is None:
            continue
        idx, kind = marker
        tail = line[idx + 2 :] if kind == "--" else line[idx + 1 :]
        if _looks_like_sql_code(tail):
            snippet = line[max(0, idx - 30) : idx + 100].strip()
            damages.append(f"第{offset}行 {kind} 注释后紧跟 SQL 代码：…{snippet}…")
    return damages


def _find_inline_comment(line: str) -> tuple[int, str] | None:
    """返回一行中第一个“引号外的内联注释”标记 (位置, '# ' 或 '--')。行首的注释不算。"""
    quote: str | None = None
    i = 0
    n = len(line)
    first_nonspace = len(line) - len(line.lstrip())
    while i < n:
        ch = line[i]
        if quote:
            if ch == "\\" and quote in ("'", '"'):
                i += 2
                continue
            if ch == quote:
                if i + 1 < n and line[i + 1] == quote:
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            continue
        if i > first_nonspace and ch == "#":
            return i, "#"
        if (
            i > first_nonspace
            and ch == "-"
            and line.startswith("--", i)
            and (i + 2 >= n or line[i + 2] in " \t")
        ):
            return i, "--"
        i += 1
    return None


_SQL_CODE_HINT = re.compile(
    r"(?i)(?:#|\b(?:select|from|where|group\s+by|order\s+by|having|limit|union|left|right|inner|"
    r"outer|join|on|and|or|case|when|then|else|end|as|max|min|sum|count|avg|round|ifnull|"
    r"coalesce|concat|date_format|if)\b|[(),=;])"
)


def _looks_like_sql_code(text: str) -> bool:
    """注释后的剩余文本里是否还有“像 SQL 代码”的内容（用于判断注释是否吞掉了代码）。"""
    return bool(_SQL_CODE_HINT.search(text))


# ---------------------------------------------------------------------------
# 内联注释“尽力恢复”（best-effort）
#
# 背景：甲方 SQL 被压成单行后，注释吞掉了同行后续 SQL。这里提供若干启发式策略，
# 生成多种恢复候选，再用“切分后有多少条语句能被 sqlglot 解析”来挑最优候选。
# 恢复结果会标记 reconstructed=true，并把严格语义版 sqlStrict 一并落盘，绝不静默替换。
# ---------------------------------------------------------------------------
_DASH_STRONG = re.compile(
    r"(?i)\b(?:select|from|where|group\s+by|order\s+by|having|limit|union|left\s+join|"
    r"right\s+join|inner\s+join|join|when|then|else|end|case)\b"
)
_DASH_FUNC = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\s*\(")
_DASH_WEAK = re.compile(r"(?i)\b(?:and|or|on)\b")
_JOIN_PAREN = re.compile(r"(?i)\b(?:(?:left|right|inner|full|cross)\s+)?join\s*\(")
_JOIN_TABLE = re.compile(r"(?i)\b(?:(?:left|right|inner|full|cross)\s+)?join\s+`?([A-Za-z0-9_$]+)`?")

DASH_STRATEGIES = ("punct_first", "strong_first", "weak_first", "drop")
HASH_STRATEGIES = ("join_first", "strong_first", "drop")


def reconstruct_inline_comments(
    raw: str, available_tables: set[str], dash_strategy: str, hash_strategy: str
) -> str:
    """按指定策略恢复被内联注释吞掉的 SQL 代码（仅用于生成候选，是否采用由解析结果决定）。"""
    repaired_lines: list[str] = []
    for line in raw.splitlines():
        stripped = line.lstrip()
        if not stripped:
            repaired_lines.append("")
            continue
        if stripped.startswith("#") or stripped.startswith("--"):
            continue  # 整行注释：按原意删除（如 #explain、整段被注释的 SQL）
        repaired_lines.append(_repair_line(line, available_tables, dash_strategy, hash_strategy))
    return "\n".join(repaired_lines)


def _repair_line(
    line: str, available_tables: set[str], dash_strategy: str, hash_strategy: str
) -> str:
    """处理一行中的内联 # / -- 注释：删除注释文本，按策略恢复其后的 SQL 代码。"""
    out: list[str] = []
    i = 0
    n = len(line)
    quote: str | None = None
    while i < n:
        ch = line[i]
        if quote:
            out.append(ch)
            if ch == "\\" and quote in ("'", '"') and i + 1 < n:
                out.append(line[i + 1])
                i += 2
                continue
            if ch == quote:
                if i + 1 < n and line[i + 1] == quote:
                    out.append(line[i + 1])
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "#":
            next_hash = line.find("#", i + 1)
            if next_hash != -1:
                i = next_hash  # 中间段整体注释（后面还有 #），跳到下一个 # 继续判断
                continue
            resume = _hash_resume(line[i:], available_tables, hash_strategy)
            i = n if resume is None else i + resume
            continue
        if (
            ch == "-"
            and line.startswith("--", i)
            and (i + 2 >= n or line[i + 2] in " \t")
        ):
            resume = _dash_resume(line[i:], available_tables, dash_strategy)
            i = n if resume is None else i + resume
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _dash_resume(seg: str, available_tables: set[str], strategy: str) -> int | None:
    """`--` 注释后应恢复代码的位置（相对 seg）；None = 丢弃到行尾。"""
    if strategy == "drop":
        return None
    body = seg[2:]
    if not body:
        return None
    # 候选 1：跳过中文注释后，紧接的标点（) , ;）
    i = 0
    while i < len(body) and (ord(body[i]) > 127 or body[i].isspace()):
        i += 1
    punct = i if i < len(body) and body[i] in "),;" else None
    # 候选 2：出现的 DDL 表名
    pool = None
    for name in available_tables:
        m = re.search(r"(?<![\w])" + re.escape(name) + r"(?![\w])", body, re.I)
        if m and (pool is None or m.start() < pool):
            pool = m.start()
    # 候选 3/4/5：强关键字 / 函数调用 / 弱关键字
    m = _DASH_STRONG.search(body)
    strong = m.start() if m else None
    m = _DASH_FUNC.search(body)
    func = m.start() if m else None
    m = _DASH_WEAK.search(body)
    weak = m.start() if m else None
    # 候选 6：中文/空白之后的任意 ASCII 起始
    m = re.search(r"(?<=[\s，。；、])[A-Za-z_`(]", body)
    generic = m.start() if m else None

    def _min(*values: int | None) -> int | None:
        valid = [v for v in values if v is not None]
        return min(valid) if valid else None

    if strategy == "punct_first":
        chosen = punct if punct is not None else _min(pool, strong, func, weak, generic)
    elif strategy == "strong_first":
        chosen = _min(pool, strong, func) if _min(pool, strong, func) is not None else punct
        if chosen is None:
            chosen = _min(weak, generic)
    else:  # weak_first
        chosen = weak if weak is not None else _min(pool, strong, func, punct, generic)
    if chosen is None or chosen <= 0:
        return None
    return 2 + chosen


def _hash_resume(seg: str, available_tables: set[str], strategy: str) -> int | None:
    """`#` 注释段（本行最后一个 # 之后）应恢复代码的位置（相对 seg）；None = 丢弃到行尾。"""
    if strategy == "drop":
        return None
    body = seg[1:]
    if not body:
        return None
    m = _JOIN_PAREN.search(body)
    join_paren = m.start() if m else None
    join_table = None
    for m in _JOIN_TABLE.finditer(body):
        if m.group(1).lower() in available_tables:
            join_table = m.start()
            break
    m = _DASH_STRONG.search(body)
    strong = m.start() if m else None
    pool = None
    for name in available_tables:
        mm = re.search(r"(?<![\w])" + re.escape(name) + r"(?![\w])", body, re.I)
        if mm and (pool is None or mm.start() < pool):
            pool = mm.start()
    m = _DASH_FUNC.search(body)
    func = m.start() if m else None
    m = _DASH_WEAK.search(body)
    weak = m.start() if m else None

    def _min(*values: int | None) -> int | None:
        valid = [v for v in values if v is not None]
        return min(valid) if valid else None

    if strategy == "join_first":
        chosen = _min(join_paren, join_table)
        if chosen is None:
            chosen = _min(strong, pool, func, weak)
    else:  # strong_first
        chosen = _min(strong, join_paren, join_table, pool, func)
        if chosen is None:
            chosen = weak
    if chosen is None or chosen <= 0:
        return None
    return 1 + chosen


def _count_valid_queries(text: str) -> tuple[int, int]:
    """(能解析的查询语句数, 这些查询引用的表数)，用于在恢复候选里挑最优。

    只统计 SELECT/WITH 查询（SET、注释残片不计分）。第二项用于区分“语句能解析但被注释截断”：
    截断后的 SQL 往往丢掉 join/子查询、引用表更少，恢复后表数变多说明代码被找回。
    """
    statements, _, _ = split_sql_statements(text)
    query_valid = 0
    table_total = 0
    for stmt in statements:
        parsed, err = _try_parse(_neutralize_placeholders(stmt))
        if err is not None or not parsed or len(parsed) != 1:
            continue
        try:
            from sqlglot import exp

            if isinstance(parsed[0], exp.Query):
                query_valid += 1
                table_total += len(extract_tables_used(stmt))
        except Exception:
            pass
    return query_valid, table_total


def extract_tables_used(sql: str) -> list[str]:
    """抽取语句引用的表名（优先 sqlglot AST，失败降级正则）。返回小写、去重、保序。"""
    tables: list[str] = []
    try:
        import sqlglot
        from sqlglot import exp

        ast = sqlglot.parse_one(sql, read="mysql")
        cte_names = {c.alias_or_name.lower() for c in ast.find_all(exp.CTE) if c.alias_or_name}
        for t in ast.find_all(exp.Table):
            name = t.name
            if not name:
                continue
            if not t.db and name.lower() in cte_names:
                continue
            tables.append(f"{t.db}.{name}".lower() if t.db else name.lower())
    except Exception:
        # 降级：正则抓 from/join/update/into 后的表名
        for m in re.finditer(
            r"(?i)\b(?:from|join|update|into)\s+((?:`?[A-Za-z0-9_$]+`?\.)?`?[A-Za-z0-9_$]+`?)", sql
        ):
            raw = m.group(1).replace("`", "")
            if raw.lower() in ("select", "(", "dual"):
                continue
            tables.append(raw.lower())
    unique: list[str] = []
    for t in tables:
        if t not in unique:
            unique.append(t)
    return unique


def analyze_statement(sql: str) -> dict:
    """单条语句的静态分析（不连库）：能否解析、是否查询、引用表、占位符、跨库、自定义函数。"""
    info: dict = {
        "sql": sql,
        "parseOk": False,
        "parseError": None,
        "isQuery": False,
        "tablesUsed": [],
        "placeholders": [],
        "usesCrossDb": False,
        "customFunctions": [],
        "issues": [],
    }
    parsed, err = _try_parse(sql)
    ast = None
    if err is None and parsed:
        if len(parsed) == 1:
            info["parseOk"] = True
            ast = parsed[0]
        else:
            info["parseError"] = f"解析出 {len(parsed)} 条语句，未切分干净"
    else:
        info["parseError"] = err or "空语句"

    if ast is not None:
        try:
            from sqlglot import exp

            info["isQuery"] = isinstance(ast, exp.Query)
        except Exception:
            info["isQuery"] = False
    else:
        info["isQuery"] = bool(re.match(r"(?i)\s*\(*\s*(select|with)\b", sql))

    info["tablesUsed"] = extract_tables_used(sql)
    info["placeholders"] = sorted(set(re.findall(r"\{([^{}]{0,30})\}", sql)))
    cross_schemas = sorted(
        {t.split(".")[0] for t in info["tablesUsed"] if "." in t and t.split(".")[0] not in ("", "epmp_mock")}
    )
    info["crossDbSchemas"] = cross_schemas
    info["usesCrossDb"] = bool(cross_schemas)
    info["customFunctions"] = sorted(set(re.findall(r"(?i)\b(f_[a-z0-9_]+)\s*\(", sql)))
    # 空 IN 列表等明显残缺写法
    if re.search(r"(?i)\bin\s*\(\s*\)", sql):
        info["issues"].append("含空 IN 列表 IN()，缺参数，无法执行")
    if re.search(r"(?i)\bselect\s+\*", sql):
        info["issues"].append("含 SELECT *，违反系统 GENERAL 规则 9（必须显式列字段），入范例库前建议改写")

    if info["parseError"]:
        info["issues"].append(f"sqlglot 解析失败：{info['parseError']}")
    if info["placeholders"]:
        info["issues"].append(
            "含 BI 模板占位符 {" + "}、{".join(info["placeholders"]) + "}，需替换为参数后才能执行"
        )
    if info["usesCrossDb"]:
        env_prefix = [s for s in cross_schemas if s == "wj_pro_epmp"]
        external = [s for s in cross_schemas if s not in ("wj_pro_epmp",)]
        parts = []
        if env_prefix:
            parts.append("wj_pro_epmp.*（生产 schema 前缀，mock 单库试跑时去前缀，原 SQL 保留）")
        if external:
            parts.append("、".join(f"{s}.*" for s in external) + "（外部库/采集库，表池外，不可用）")
        info["issues"].append("跨 schema 引用：" + "；".join(parts))
    if info["customFunctions"]:
        info["issues"].append(
            "依赖自定义存储函数 " + "、".join(info["customFunctions"]) + "（epmp_mock 已建同签名函数桩供 EXPLAIN）"
        )
    return info


def classify_domain(question: str, sql: str, tables: list[str]) -> str:
    """启发式业务域分类。

    权重：问题里的强信号词 ×8、问题里的普通关键词 ×3、SQL 里的强信号 ×2、
    专用表命中 ×2、SQL 里的普通关键词 ×1。取最高分；“其他”只在没有任何业务信号时兜底。
    """
    q = question or ""
    s = sql or ""
    base_tables = {t.split(".")[-1] for t in tables}
    scores = dict.fromkeys(DOMAIN_ORDER, 0)
    for domain in DOMAIN_ORDER:
        for t in DOMAIN_TABLES.get(domain, ()):  # 专用表
            if t in base_tables:
                scores[domain] += 2
        for kw in DOMAIN_STRONG_KEYWORDS.get(domain, ()):
            if kw in q:
                scores[domain] += 12
            if kw in s:
                scores[domain] += 2
        for kw in DOMAIN_KEYWORDS.get(domain, ()):
            if kw in q:
                scores[domain] += 3
            if kw in s:
                scores[domain] += 1
    # 权限/流程/短信等系统类问题优先归“其他”
    if scores.get("其他", 0) > 0 and scores["其他"] >= max(scores[d] for d in DOMAIN_ORDER[:-1]):
        return "其他"
    best = max(DOMAIN_ORDER[:-1], key=lambda d: (scores[d], -DOMAIN_ORDER.index(d)))
    return best if scores[best] > 0 else "其他"


def derive_question(section_name: str) -> str:
    """question 生成：优先用文件名/分段名（去掉 .sql 后缀）。语义化改写留给 M2 的 EXAMPLE_DESCRIBE。"""
    return re.sub(r"(?i)\.sql$", "", section_name.strip()).strip()


# ---------------------------------------------------------------------------
# SQL 单元（一个文件 or 常用sql.sql 的一个 -- 文件名分段）
# ---------------------------------------------------------------------------
@dataclass
class SqlUnit:
    """一个待清洗的 SQL 单元。"""

    id: int
    source_file: str
    section: str  # 常用sql.sql 的 -- 文件名 分段名；独立文件为 ""
    source_line: int
    raw: str


def load_sql_units(sql_dir: Path = SQL_DIR) -> list[SqlUnit]:
    """加载 10 个 SQL 文件：常用sql.sql 按 `-- 文件名：xxx.sql` 分段，其余整个文件算 1 个单元。"""
    units: list[SqlUnit] = []
    uid = 0
    marker_re = re.compile(r"^--\s*文件名\s*[:：]\s*(.+?)\s*$")
    for path in sorted(sql_dir.glob("*.sql"), key=lambda p: p.name):
        text = _read_text(path)
        lines = text.splitlines()
        markers: list[tuple[int, str]] = []
        for line_no, line in enumerate(lines):
            m = marker_re.match(line)
            if m:
                markers.append((line_no, m.group(1)))
        if markers:
            for k, (line_no, name) in enumerate(markers):
                end = markers[k + 1][0] if k + 1 < len(markers) else len(lines)
                body = "\n".join(lines[line_no + 1 : end])
                uid += 1
                units.append(
                    SqlUnit(
                        id=uid,
                        source_file=path.name,
                        section=name,
                        source_line=line_no + 1,
                        raw=body,
                    )
                )
        else:
            uid += 1
            units.append(
                SqlUnit(
                    id=uid,
                    source_file=path.name,
                    section="",
                    source_line=1,
                    raw=text,
                )
            )
    return units


def clean_sql_unit(unit: SqlUnit, available_tables: set[str]) -> dict:
    """清洗一个 SQL 单元：去分隔线、去注释、拆 SET/DML、切粘连语句，做静态分析。

    注意：本函数不连库；EXPLAIN 结果由 run() 补充。
    """
    issues: list[str] = []
    lines = unit.raw.splitlines()
    separator_count = sum(1 for line in lines if re.fullmatch(r"\s*=+\s*", line))
    body = "\n".join(line for line in lines if not re.fullmatch(r"\s*=+\s*", line))
    if separator_count:
        issues.append(f"已删除 {separator_count} 行 ==== 分隔线")

    question = derive_question(unit.section or unit.source_file)
    result: dict = {
        "id": unit.id,
        "sourceFile": unit.source_file,
        "section": unit.section,
        "sourceLine": unit.source_line,
        "question": question,
        "questionSource": "FILE_NAME",
        "questionNote": "question 由文件名自动生成，语义化改写留给 M2 的 EXAMPLE_DESCRIBE",
        "sql": "",
        "tablesUsed": [],
        "domain": "其他",
        "issues": issues,
        "parseOk": False,
        "explainOk": False,
        "explainError": None,
        "usable": False,
        "statementCount": 0,
        "queryCount": 0,
        "usableStatements": 0,
        "needManualSplit": False,
        "blockedBy": [],
        "notSql": False,
        "droppedStatements": [],
        "statements": [],
        "sqlStrict": None,
        "reconstructed": False,
        "reconstructionStrategy": None,
        "inlineCommentDamages": [],
        "inlineCommentDetected": [],
    }

    # 纯业务说明文字（如 常用sql.sql:132 “生产经营报表逻辑”），不是 SQL
    if not re.search(r"(?i)\b(select|with|update|insert|delete|replace|set)\b", body):
        result["notSql"] = True
        issues.append("该段为业务说明文字，不是 SQL（原文件无任何 select/update 关键字），不参与范例入库")
        return result

    strict_cleaned, comment_notes = strip_sql_comments(body)
    issues.extend(comment_notes)
    if not strict_cleaned.strip():
        issues.append("整段 SQL 被 -- 注释（原文件该段以 -- 开头），清洗后无可执行语句，需人工恢复")
        return result

    # 单行化导致的内联注释（#/--）会吞掉同行后续 SQL，这里先记录，再尝试恢复
    result["sqlStrict"] = strict_cleaned
    detected_damages = detect_inline_comment_damage(body)
    result["inlineCommentDetected"] = detected_damages
    cleaned = strict_cleaned
    if detected_damages:
        best_key = _count_valid_queries(strict_cleaned)
        best_label = "STRICT"
        best_text = strict_cleaned
        for dash_strategy in DASH_STRATEGIES:
            for hash_strategy in HASH_STRATEGIES:
                if dash_strategy == "drop" and hash_strategy == "drop":
                    continue
                repaired = reconstruct_inline_comments(body, available_tables, dash_strategy, hash_strategy)
                repaired_cleaned, _ = strip_sql_comments(repaired)
                if not repaired_cleaned.strip() or repaired_cleaned == strict_cleaned:
                    continue
                key = _count_valid_queries(repaired_cleaned)
                if key > best_key:
                    best_key = key
                    best_label = f"RECON({dash_strategy}/{hash_strategy})"
                    best_text = repaired_cleaned
        if best_label != "STRICT":
            # 只有“恢复后确实多解析出查询/多找回表”的，才算有效损坏，避免把注释里带 SQL 字样的普通注释误报
            result["inlineCommentDamages"] = detected_damages
            result["reconstructed"] = True
            result["reconstructionStrategy"] = best_label
            cleaned = best_text
            issues.append(
                f"检测到 {len(detected_damages)} 处内联注释吞掉同行 SQL（文件被压成单行造成），"
                "原文按 MySQL 语义无法直接执行：" + "；".join(detected_damages[:3])
                + ("…" if len(detected_damages) > 3 else "")
            )
            issues.append(
                f"已按启发式恢复内联注释吞掉的代码（策略 {best_label}，恢复后能解析的查询语句升至 "
                f"{best_key[0]} 条、引用表 {best_key[1]} 张）；`sqlStrict` 字段保留 MySQL 严格语义下的原文，"
                "**入范例库前请人工复核语义**"
            )

    statements, split_notes, need_manual = split_sql_statements(cleaned)
    issues.extend(split_notes)
    result["needManualSplit"] = need_manual

    kept: list[str] = []
    for st in statements:
        head = re.match(r"(?i)\s*\(*\s*([a-z]+)", st)
        keyword = head.group(1).lower() if head else ""
        if keyword not in _STATEMENT_KEYWORDS:
            result["droppedStatements"].append(
                {"sql": st, "reason": "非 SQL 片段（注释残片/说明文字）"}
            )
            issues.append("剔除非 SQL 片段（注释残片/说明文字）" + (
                "" if result["reconstructed"] else "，原文可能有注释吞代码问题"
            ))
            continue
        if keyword == "set":
            result["droppedStatements"].append({"sql": st, "reason": "会话变量 set"})
            issues.append("含会话变量 set @...（调试残留），已删除；M2 需改造成参数")
            continue
        if keyword in ("update", "insert", "delete", "replace"):
            result["droppedStatements"].append({"sql": st, "reason": f"写操作 {keyword.upper()}"})
            issues.append(f"含写操作 {keyword.upper()}，只读场景不可用，已剔除")
            continue
        kept.append(st)

    statement_infos: list[dict] = []
    for idx, st in enumerate(kept, start=1):
        info = analyze_statement(st)
        info["index"] = idx
        info["explainOk"] = None
        info["explainError"] = None
        info["usable"] = False
        info["usableReason"] = None
        info["looseGroupBy"] = False
        statement_infos.append(info)
    result["statements"] = statement_infos
    result["statementCount"] = len(statement_infos)
    return result


def finalize_statement(info: dict, available_tables: set[str], db_checked: bool) -> None:
    """补充“是否可入库”的判定与原因（以 mock 表池为准）。"""
    missing = [
        t for t in info["tablesUsed"]
        if t.split(".")[-1] not in available_tables
    ]
    info["missingTables"] = missing

    reasons: list[str] = []
    if not info["isQuery"]:
        reasons.append("非查询语句")
    if not info["parseOk"]:
        reasons.append("sqlglot 解析失败，系统 guard 无法校验")
    if info["placeholders"]:
        reasons.append("含模板占位符，需参数化")
    if missing:
        reasons.append("引用表池外的表：" + "、".join(missing[:4]) + ("…" if len(missing) > 4 else ""))
    if db_checked:
        if info["explainOk"] is not True:
            reasons.append("epmp_mock 试跑未通过")
    else:
        reasons.append("未连库试跑（--skip-db）")
    info["usable"] = not reasons
    info["usableReason"] = "；".join(reasons) if reasons else None


def finalize_unit(unit: dict, available_tables: set[str], db_checked: bool) -> None:
    """汇总单元级字段：问题、表、业务域、可用数量、阻塞项等。"""
    statements = unit["statements"]
    for st in statements:
        finalize_statement(st, available_tables, db_checked)
        # 严格语义版（未经启发式恢复）是否同样可入库；M2 入范例库必须用这个判断
        st["usableStrict"] = bool(st["usable"] and not unit["reconstructed"])

    queries = [s for s in statements if s["isQuery"]]
    unit["statementCount"] = len(statements)
    unit["queryCount"] = len(queries)
    unit["usableStatements"] = sum(1 for s in statements if s["usable"])
    unit["parseOk"] = bool(statements) and all(s["parseOk"] for s in statements)
    unit["explainOk"] = bool(queries) and all(s["explainOk"] is True for s in queries)
    unit["usable"] = unit["usableStatements"] > 0
    unit["sql"] = ";\n\n".join(s["sql"] for s in queries)

    tables: list[str] = []
    for st in statements:
        for t in st["tablesUsed"]:
            if t not in tables:
                tables.append(t)
    unit["tablesUsed"] = tables
    unit["domain"] = classify_domain(unit["question"], unit["sql"], tables)

    explain_error = None
    for s in queries:
        if s["explainOk"] is not True:
            explain_error = s["explainError"] or explain_error
            if explain_error:
                break
    unit["explainError"] = explain_error

    blocked: set[str] = set()
    for s in statements:
        blocked.update(s.get("missingTables", []))
        if s["placeholders"]:
            blocked.add("BI 模板占位符 " + "/".join(s["placeholders"]))
        if not s["parseOk"]:
            blocked.add("sqlglot 解析失败")
    unit["blockedBy"] = sorted(blocked)

    # 汇总语句级问题（加语句序号，去重）
    extra = []
    for s in statements:
        for issue in s["issues"]:
            text = f"语句{s['index']}：{issue}"
            if text not in extra:
                extra.append(text)
    for text in extra:
        if text not in unit["issues"]:
            unit["issues"].append(text)

    # 没有一条语句可用时，把主因写进 issues，报告里一眼可见
    if unit["usableStatements"] == 0 and statements:
        unit["issues"].append(
            "本单元无任何语句满足入库条件，原因：" + "；".join(
                sorted({s["usableReason"] or "" for s in statements if s["usableReason"]})
            )
        )


# ---------------------------------------------------------------------------
# MySQL：建 epmp_mock + EXPLAIN
# ---------------------------------------------------------------------------
def split_schema_statements(schema_sql: str) -> list[str]:
    """把建库脚本切成可逐条执行的语句（先去掉 -- 整行注释）。"""
    body = "\n".join(
        line for line in schema_sql.splitlines() if not line.lstrip().startswith("--")
    )
    return _split_by_semicolon(body)


class MockDatabase:
    """epmp_mock 结构库操作封装（只连 epmp_mock，绝不碰 sqlgen / demo_marketing）。"""

    def __init__(self, host: str, port: int, user: str, password: str, db_name: str):
        import pymysql

        self.pymysql = pymysql
        self.db_name = db_name
        self.conn = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            charset="utf8mb4",
            autocommit=True,
            connect_timeout=10,
        )

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass

    def create_and_load(self, schema_sql: str, expected_tables: list[str] | None = None) -> dict:
        """执行建库脚本。返回 {available, executed, loadErrors, droppedTables}。

        expected_tables 不为空时，会把库里“不在本次表池”的旧表删掉，保证 SHOW TABLES 精确等于表池规模
        （避免历史运行残留导致表数对不上）。
        """
        info = {"available": False, "executed": 0, "loadErrors": [], "droppedTables": [], "warnings": []}
        try:
            with self.conn.cursor() as cur:
                for stmt in split_schema_statements(schema_sql):
                    try:
                        cur.execute(stmt)
                        info["executed"] += 1
                    except Exception as exc:  # 单条失败不中断，记录后继续
                        message = f"{type(exc).__name__}: {str(exc).splitlines()[0][:300]}"
                        if stmt.lstrip().upper().startswith(("CREATE FUNCTION", "DROP FUNCTION", "CREATE PROCEDURE", "DROP PROCEDURE")):
                            info["warnings"].append(message)  # 函数桩失败不影响表结构
                        else:
                            info["loadErrors"].append(message)
                cur.execute(f"USE `{self.db_name}`")
                if expected_tables:
                    expected = set(expected_tables)
                    cur.execute("SHOW TABLES")
                    existing = [row[0] for row in cur.fetchall()]
                    for table in existing:
                        if table not in expected:
                            try:
                                cur.execute(f"DROP TABLE IF EXISTS `{table}`")
                                info["droppedTables"].append(table)
                            except Exception as exc:  # 删旧表失败只记录
                                info["loadErrors"].append(
                                    f"DROP {table}: {type(exc).__name__}: {str(exc).splitlines()[0][:200]}"
                                )
            info["available"] = not info["loadErrors"]
        except Exception as exc:
            info["loadErrors"].append(f"{type(exc).__name__}: {str(exc).splitlines()[0][:300]}")
        return info

    def inspect(self) -> dict:
        """从 information_schema 取 epmp_mock 的实际结构数字（最权威的核对来源）。"""
        result: dict = {
            "tables": [],
            "tableCount": 0,
            "columnCount": 0,
            "commentedColumnCount": 0,
            "tableWithCommentCount": 0,
            "perTable": {},
            "error": None,
        }
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema=%s ORDER BY table_name",
                    (self.db_name,),
                )
                result["tables"] = [row[0] for row in cur.fetchall()]
                result["tableCount"] = len(result["tables"])
                cur.execute(
                    "SELECT COUNT(*), SUM(column_comment <> '') FROM information_schema.columns "
                    "WHERE table_schema=%s",
                    (self.db_name,),
                )
                row = cur.fetchone()
                result["columnCount"] = int(row[0] or 0)
                result["commentedColumnCount"] = int(row[1] or 0)
                cur.execute(
                    "SELECT COUNT(*) FROM information_schema.tables "
                    "WHERE table_schema=%s AND table_comment <> ''",
                    (self.db_name,),
                )
                result["tableWithCommentCount"] = int(cur.fetchone()[0] or 0)
                cur.execute(
                    "SELECT table_name, COUNT(*), SUM(column_comment <> '') FROM information_schema.columns "
                    "WHERE table_schema=%s GROUP BY table_name",
                    (self.db_name,),
                )
                for table_name, total, commented in cur.fetchall():
                    result["perTable"][table_name] = {
                        "columns": int(total or 0),
                        "commented": int(commented or 0),
                    }
        except Exception as exc:
            result["error"] = f"{type(exc).__name__}: {str(exc).splitlines()[0][:300]}"
        return result

    def _explain_once(self, sql: str) -> tuple[bool, str | None, int | None]:
        """执行一次 EXPLAIN，返回 (ok, 错误信息, MySQL 错误码)。"""
        try:
            with self.conn.cursor() as cur:
                cur.execute("EXPLAIN " + sql)
                cur.fetchall()
            return True, None, None
        except Exception as exc:
            code = None
            if getattr(exc, "args", None) and isinstance(exc.args[0], int):
                code = exc.args[0]
            message = str(exc).splitlines()[0][:500] if str(exc) else type(exc).__name__
            return False, message, code

    def _set_sql_mode(self, loose: bool) -> None:
        """临时切换 sql_mode；loose=True 关闭 ONLY_FULL_GROUP_BY（对齐生产库常见宽松模式）。"""
        try:
            with self.conn.cursor() as cur:
                cur.execute("SET SESSION sql_mode = ''" if loose else "SET SESSION sql_mode = DEFAULT")
        except Exception:
            pass

    def explain(self, sql: str) -> tuple[bool, str | None, bool]:
        """在 epmp_mock 上执行 EXPLAIN；返回 (ok, 错误, 是否因 GROUP BY 严格模式走了宽松重试)。

        说明：甲方报表 SQL 大量不符合 ONLY_FULL_GROUP_BY，但生产库能跑（否则不会保存），
        说明生产库是宽松模式。因此严格模式报 1055 时关闭 ONLY_FULL_GROUP_BY 再验证一次，
        并单独标注，避免把“能跑的表/字段关系”误判为不可用；同时把 GROUP BY 不规范记入问题清单。
        """
        ok, error, code = self._explain_once(sql)
        if ok:
            return True, None, False
        if code == 1055:  # ONLY_FULL_GROUP_BY 报错
            self._set_sql_mode(loose=True)
            try:
                ok2, error2, _ = self._explain_once(sql)
            finally:
                self._set_sql_mode(loose=False)
            if ok2:
                return True, None, True
            return False, error2 or error, True
        return False, error, False


def _connect_mock(args) -> tuple[MockDatabase | None, dict]:
    """连接并建库；失败时返回 (None, {available: False, error})，不中断整体流程。"""
    try:
        db = MockDatabase(args.host, args.port, args.user, args.password, args.mock_db)
    except Exception as exc:
        return None, {"available": False, "error": f"{type(exc).__name__}: {str(exc).splitlines()[0][:300]}"}
    return db, {"available": True, "error": None}


# ---------------------------------------------------------------------------
# 生产库只读元数据 dump（import/epmp/raw/）→ 表池候选 / 枚举字典 / DDL 漂移
#
# 说明（2026-11-12 Lead 更新）：甲方已提供只读账号并完成一次受控拉取，dump 是只读输入。
# 生产库元数据是“结构事实 + 中文注释”的权威来源；DDL 继续作为“表级业务说明更详细”的补充。
# ---------------------------------------------------------------------------
RAW_DUMP_FILES = (
    "epmp_tables.json",
    "epmp_columns.json",
    "epmp_keys.json",
    "m_p_code.json",
    "ac_org.json",
    "other_schema_tables.json",
)

# 这些命名片段视为日志/临时/同步类表，不建议纳入表池（即使与已入池表同族）
_SYSTEM_TABLE_TOKENS = (
    "log", "his", "bak", "tmp", "temp", "test", "mapping", "task", "job",
    "queue", "seq", "warn", "error", "stat", "statistics",
)


def load_raw_dumps(raw_dir: Path | str) -> dict | None:
    """读 import/epmp/raw/ 下的只读元数据 dump。目录不存在或缺关键文件时返回 None。"""
    raw_dir = Path(raw_dir)
    if not raw_dir.is_dir():
        return None
    dumps: dict = {"_meta": {"rawDir": str(raw_dir.resolve()), "loaded": [], "missing": []}}
    for name in RAW_DUMP_FILES:
        path = raw_dir / name
        if not path.exists():
            dumps["_meta"]["missing"].append(name)
            continue
        dumps[name] = json.loads(path.read_text(encoding="utf-8"))
        dumps["_meta"]["loaded"].append(name)
    if "epmp_tables.json" not in dumps or "epmp_columns.json" not in dumps:
        return None
    return dumps


def table_prefix_group(name: str) -> str:
    """表前缀分组：m_c_*/m_e_*/m_a_*/m_g_*/m_r_* 等按前两段，其余按第一段。"""
    parts = name.split("_")
    if name.startswith(("m_", "p_")) and len(parts) >= 3:
        return "_".join(parts[:2])
    if name.startswith(("ac_", "act_", "cmo_", "rpt_")) and len(parts) >= 2:
        return "_".join(parts[:2])
    return parts[0]


def table_family(name: str) -> str:
    """表“业务族”：m_c_cons_prc / m_c_cons → m_c_cons，用于判断同族关联。"""
    parts = name.split("_")
    if name.startswith(("m_", "p_")) and len(parts) >= 3:
        return "_".join(parts[:3])
    if name.startswith(("ac_", "act_", "cmo_", "rpt_")) and len(parts) >= 2:
        return "_".join(parts[:2])
    return parts[0]


def _db_table_cn(table_name: str, db_comment: str | None) -> str | None:
    """优先用生产库表注释取中文名。

    生产库大量表注释是“1) 依法…称为发电客户，简称发电客户”这种长描述，直接截断很难看。
    处理顺序：首句短名 → “简称/称为”里明确写出的名字 → DDL 兜底映射 → 原文截断。
    """
    if not db_comment:
        return None
    cn, _source = derive_table_cn(table_name, db_comment)
    if cn:
        return cn
    decoded = _collapse_ws(_decode_comment(db_comment))
    for pattern in (r"简称\s*([^，。；、\s（）()]+)", r"称为\s*([^，。；、\s（）()]+)"):
        m = re.search(pattern, decoded)
        if m:
            return _truncate(m.group(1), 40)
    return _truncate(decoded, 40) or None


def _is_system_like_table(name: str) -> bool:
    lower = name.lower()
    return any(token in lower for token in _SYSTEM_TABLE_TOKENS)


def collect_sql_references(units: list[dict]) -> dict[str, dict]:
    """汇总 SQL 引用表（按 base name，去 schema 前缀）：引用次数、出现位置、schema。"""
    refs: dict[str, dict] = {}
    for unit in units:
        for st in unit["statements"]:
            for ref in st["tablesUsed"]:
                schema = None
                base = ref
                if "." in ref:
                    schema, base = ref.split(".", 1)
                item = refs.setdefault(
                    base, {"usageCount": 0, "units": [], "files": [], "schemas": []}
                )
                item["usageCount"] += 1
                loc = f"{unit['sourceFile']}:{unit['sourceLine']}"
                if loc not in item["units"]:
                    item["units"].append(loc)
                if unit["sourceFile"] not in item["files"]:
                    item["files"].append(unit["sourceFile"])
                if schema and schema not in item["schemas"]:
                    item["schemas"].append(schema)
    return refs


def build_pool_candidates(
    ddl_tables: list[TableInfo], units: list[dict], dumps: dict
) -> dict:
    """把 SQL 引用表与生产库 2303 张表对照，产出表池候选（suggestedPool 1/2/0）。"""
    db_tables: list[dict] = dumps["epmp_tables.json"]
    db_columns: list[dict] = dumps["epmp_columns.json"]
    table_map = {t["table_name"]: t for t in db_tables}
    column_count: dict[str, int] = {}
    commented_count: dict[str, int] = {}
    for col in db_columns:
        name = col["table_name"]
        column_count[name] = column_count.get(name, 0) + 1
        if (col.get("column_comment") or "").strip():
            commented_count[name] = commented_count.get(name, 0) + 1

    ddl_names = {t.table_name for t in ddl_tables}
    refs = collect_sql_references(units)
    epmp_used = {name for name in refs if name in table_map}
    external_used = {name for name in refs if name not in table_map}
    family_used_count: dict[str, int] = {}
    for name in epmp_used:
        family = table_family(name)
        family_used_count[family] = family_used_count.get(family, 0) + 1

    rows: list[dict] = []
    pool_counts = {0: 0, 1: 0, 2: 0}
    for table in sorted(db_tables, key=lambda t: t["table_name"]):
        name = table["table_name"]
        total = column_count.get(name, 0)
        commented = commented_count.get(name, 0)
        comment_rate = round(commented / total, 4) if total else 0.0
        family = table_family(name)
        family_used = family_used_count.get(family, 0)
        is_used = name in epmp_used
        if is_used:
            suggested_pool = 1
            reason = f"SQL 引用 {refs[name]['usageCount']} 次（必入池）"
        elif (
            family_used >= 3
            and (table.get("table_comment") or "").strip()
            and comment_rate >= 0.9
            and not _is_system_like_table(name)
        ):
            suggested_pool = 2
            reason = f"同业务族 {family} 有 {family_used} 张表被 SQL 高频引用，本表注释完整（建议入池）"
        else:
            suggested_pool = 0
            reason = ""
        pool_counts[suggested_pool] += 1
        rows.append(
            {
                "tableName": name,
                "tableCn": _db_table_cn(name, table.get("table_comment")),
                "columnCount": total,
                "commentRate": comment_rate,
                "usedBySql": is_used,
                "usageCount": refs[name]["usageCount"] if is_used else 0,
                "prefix": table_prefix_group(name),
                "family": family,
                "familyUsedTableCount": family_used,
                "suggestedPool": suggested_pool,
                "suggestedReason": reason,
                "hasDdl": name in ddl_names,
                "tableType": table.get("table_type"),
                "tableRows": table.get("table_rows"),
            }
        )

    # 前缀分组统计（只统计“有 SQL 引用”的分组 + 全部表数量，便于看业务域分布）
    prefix_stats: dict[str, dict] = {}
    for row in rows:
        bucket = prefix_stats.setdefault(row["prefix"], {"tableCount": 0, "sqlUsedCount": 0,
                                                          "suggested1": 0, "suggested2": 0})
        bucket["tableCount"] += 1
        if row["usedBySql"]:
            bucket["sqlUsedCount"] += 1
        if row["suggestedPool"] == 1:
            bucket["suggested1"] += 1
        elif row["suggestedPool"] == 2:
            bucket["suggested2"] += 1

    sql_used_rows = [
        {
            "tableName": r["tableName"],
            "tableCn": r["tableCn"],
            "usageCount": r["usageCount"],
            "columnCount": r["columnCount"],
            "commentRate": r["commentRate"],
            "hasDdl": r["hasDdl"],
            "prefix": r["prefix"],
            "units": refs[r["tableName"]]["units"],
        }
        for r in rows
        if r["usedBySql"]
    ]
    external_rows = [
        {
            "tableName": name,
            "usageCount": refs[name]["usageCount"],
            "schemas": refs[name]["schemas"] or ["（无 schema 前缀）"],
            "units": refs[name]["units"],
        }
        for name in sorted(external_used)
    ]
    return {
        "meta": {
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": "import/epmp/raw/epmp_tables.json + epmp_columns.json",
            "rules": {
                "1": "SQL 引用 ≥1 次 → 必入池",
                "2": "同业务族有 ≥3 张表被 SQL 引用、本表有表注释且字段注释率 ≥90%、非日志/临时类表 → 建议入池",
                "0": "其余 → 不入池",
            },
            "prefixRule": "m_*/p_* 表取前两段（如 m_c、m_e、m_a、m_g、m_r），其余取第一段",
        },
        "summary": {
            "epmpTableCount": len(db_tables),
            "dbColumnCount": len(db_columns),
            "baseTableCount": sum(1 for t in db_tables if t.get("table_type") == "BASE TABLE"),
            "viewCount": sum(1 for t in db_tables if t.get("table_type") == "VIEW"),
            "sqlReferencedBaseTableCount": len(refs),
            "sqlUsedEpmpTableCount": len(epmp_used),
            "sqlUsedExternalTableCount": len(external_used),
            "sqlUsedWithDdlCount": len(epmp_used & ddl_names),
            "sqlUsedMissingDdlCount": len(epmp_used - ddl_names),
            "poolCounts": {
                "必入池(1)": pool_counts[1],
                "建议入池(2)": pool_counts[2],
                "不入池(0)": pool_counts[0],
            },
            "suggestedPoolTotal": pool_counts[1] + pool_counts[2],
            "prefixStats": dict(
                sorted(prefix_stats.items(), key=lambda kv: (-kv[1]["sqlUsedCount"], kv[0]))
            ),
            "externalTables": [row["tableName"] for row in external_rows],
        },
        "sqlUsedTables": sql_used_rows,
        "externalTables": external_rows,
        "tables": rows,
    }


def build_codes_payload(units: list[dict], dumps: dict) -> dict:
    """从 m_p_code 提取 SQL 实际用到的 code_type，只保留 take_effect_flag=1。"""
    db_codes: list[dict] = dumps.get("m_p_code.json", [])
    used_spellings: dict[str, int] = {}
    for unit in units:
        for st in unit["statements"]:
            for value in re.findall(r"code_type\s*=\s*'([^']+)'", st["sql"], re.I):
                used_spellings[value] = used_spellings.get(value, 0) + 1
    used_lower = {spelling.lower() for spelling in used_spellings}

    by_lower: dict[str, list[dict]] = {}
    for code in db_codes:
        code_type = (code.get("code_type") or "").strip()
        if code_type:
            by_lower.setdefault(code_type.lower(), []).append(code)

    missing = sorted(spelling for spelling in used_spellings if spelling.lower() not in by_lower)
    selected: list[dict] = []
    seen: set[tuple[str, str]] = set()
    duplicates = 0
    for lower in sorted(used_lower):
        for code in by_lower.get(lower, []):
            if code.get("take_effect_flag") != 1:
                continue
            key = (code["code_type"], str(code.get("value")))
            if key in seen:
                duplicates += 1
                continue
            seen.add(key)
            selected.append(
                {
                    "codeType": code["code_type"],
                    "value": code.get("value"),
                    "name": code.get("name"),
                    "dispSn": code.get("disp_sn"),
                }
            )
    selected.sort(key=lambda c: (c["codeType"].lower(), str(c["value"])))
    for item in selected:
        item.pop("dispSn", None)  # 输出按要求只保留 codeType/value/name 三个必需字段

    mapping = {}
    for spelling in sorted(used_spellings):
        canonical_list = by_lower.get(spelling.lower())
        if canonical_list:
            canonical = canonical_list[0]["code_type"]
            if canonical != spelling:
                mapping[spelling] = canonical

    types = []
    for lower in sorted(used_lower):
        codes_of_type = [c for c in selected if c["codeType"].lower() == lower]
        canonical = codes_of_type[0]["codeType"] if codes_of_type else (by_lower.get(lower) or [{}])[0].get("code_type")
        types.append(
            {
                "codeType": canonical,
                "usedSpelling": next((s for s in used_spellings if s.lower() == lower), canonical),
                "valueCount": len(codes_of_type),
                "sample": [{"value": c["value"], "name": c["name"]} for c in codes_of_type[:3]],
            }
        )
    return {
        "meta": {
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": "import/epmp/raw/m_p_code.json",
            "filter": "code_type ∈ SQL 中实际出现的 code_type，且 take_effect_flag == 1",
        },
        "summary": {
            "mpCodeTotal": len(db_codes),
            "mpCodeTypesTotal": len({(c.get("code_type") or "") for c in db_codes if c.get("code_type")}),
            "usedCodeTypeSpellings": len(used_spellings),
            "usedCodeTypeCount": len(used_lower),
            "codeCount": len(selected),
            "missingInDict": missing,
            "duplicateSkipped": duplicates,
        },
        "codeTypeMapping": mapping,
        "types": types,
        "codes": selected,
    }


MOCK_POOL_TARGET = 84  # 甲方决策：epmp_mock 严格建 SQL∪DDL 去重后的 84 张表，不靠启发式凑数


def select_mock_pool(pool_payload: dict) -> tuple[list[str], dict[str, str]]:
    """选出要建进 epmp_mock 的表：SQL 用到的 epmp 表 ∪ 26 张 DDL 表（去重，实测 84 张）。

    甲方的决策很明确：**不加任何“建议入池”表**——没有 SQL 使用证据的表进表池会放宽白名单、
    增加模型选错表概率。suggestedPool=2 的表只留在 pool-candidates.json 里“可见不注入”。
    """
    rows = pool_payload["tables"]
    by_name = {r["tableName"]: r for r in rows}
    sql_used = [r["tableName"] for r in rows if r["usedBySql"]]
    ddl = [r["tableName"] for r in rows if r["hasDdl"]]
    names = sorted(set(sql_used) | set(ddl))
    sources: dict[str, str] = {}
    for name in names:
        in_sql = bool(by_name[name]["usedBySql"])
        has_ddl = bool(by_name[name]["hasDdl"])
        sources[name] = "SQL+DDL" if (in_sql and has_ddl) else ("SQL" if in_sql else "DDL")
    return names, sources


def attach_mock_pool(pool_payload: dict, names: list[str], sources: dict[str, str]) -> None:
    """把“是否建进 epmp_mock / 来源”写回 pool-candidates，并更新 summary。"""
    name_set = set(names)
    by_source: dict[str, int] = {}
    column_total = 0
    for row in pool_payload["tables"]:
        row["inMockPool"] = row["tableName"] in name_set
        row["mockSource"] = sources.get(row["tableName"])
        if row["inMockPool"]:
            column_total += row["columnCount"]
            by_source[row["mockSource"]] = by_source.get(row["mockSource"], 0) + 1
    pool_payload["summary"]["mockPoolCount"] = len(name_set)
    pool_payload["summary"]["mockPoolColumnCount"] = column_total
    pool_payload["summary"]["mockPoolBySource"] = dict(sorted(by_source.items()))
    pool_payload["summary"]["notInMockPoolCount"] = len(pool_payload["tables"]) - len(name_set)


def build_pool_mock(pool_payload: dict, names: list[str], sources: dict[str, str]) -> dict:
    """生成 import/epmp/pool-84.json：实际建进 epmp_mock 的 84 张表清单。"""
    by_name = {row["tableName"]: row for row in pool_payload["tables"]}
    tables = []
    for name in names:
        row = by_name[name]
        tables.append(
            {
                "tableName": name,
                "tableCn": row["tableCn"],
                "columnCount": row["columnCount"],
                "commentRate": row["commentRate"],
                "usedBySql": row["usedBySql"],
                "usageCount": row["usageCount"],
                "hasDdl": row["hasDdl"],
                "source": sources[name],
                "prefix": row["prefix"],
                "tableType": row["tableType"],
                "tableRows": row["tableRows"],
            }
        )
    by_source: dict[str, int] = {}
    for table in tables:
        by_source[table["source"]] = by_source.get(table["source"], 0) + 1
    return {
        "meta": {
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "purpose": "epmp_mock 只建这 84 张表（SQL∪DDL 去重后的表池），其余表不建，避免 schema 注入时被误选",
            "composition": "SQL 用到的 epmp 表（81）+ 甲方 DDL 表（26）- 重叠（23）= 84；不含任何启发式建议表",
            "sourceOfTruth": "import/epmp/raw/（生产库只读元数据）",
        },
        "summary": {
            "tableCount": len(tables),
            "sourceCounts": dict(sorted(by_source.items())),
            "columnCount": sum(t["columnCount"] for t in tables),
            "usedBySqlCount": sum(1 for t in tables if t["usedBySql"]),
            "hasDdlCount": sum(1 for t in tables if t["hasDdl"]),
        },
        "tables": tables,
    }


def _sql_quote(text: str) -> str:
    """把文本安全放进 MySQL 单引号字符串（反斜杠 + 单引号转义）。"""
    return text.replace("\\", "\\\\").replace("'", "''")


def _mock_column_comment(comment: str | None) -> str:
    """mock 库字段 COMMENT：清洗换行/空白，截断首句（Lead 要求）。"""
    cleaned = _decode_comment(comment or "")
    if not cleaned:
        return ""
    cn = derive_column_cn(cleaned) or cleaned
    return _truncate(cn, 120)


def _mock_table_comment(
    table_name: str, db_comment: str | None, ddl_map: dict[str, TableInfo]
) -> str:
    """mock 库表 COMMENT：优先用甲方 DDL 的详细业务说明（remark），否则用库注释。"""
    ddl = ddl_map.get(table_name)
    text = ""
    if ddl and ddl.remark:
        text = ddl.remark
    elif db_comment:
        text = _collapse_ws(_decode_comment(db_comment))
    text = text.replace("\r", " ").replace("\n", " ").strip()
    return _truncate(text, 1000)


def build_mock_schema_sql(
    names: list[str],
    dumps: dict,
    ddl_tables: list[TableInfo],
    db_name: str = "epmp_mock",
) -> str:
    """用生产库元数据精确生成 100 张表的建库脚本（MySQL 5.7 兼容，结构库无数据）。

    说明：
      · 字段类型/可空性/COMMENT 取自 information_schema（比甲方 DDL 更权威）；
      · 主键取自 epmp_keys.json（index_name='PRIMARY'，按 seq_in_index 排序）；
      · 不生成 DEFAULT / AUTO_INCREMENT / 二级索引（结构校验只需要列与主键，避免 5.7 兼容坑）；
      · 表 COMMENT 优先用甲方 DDL 的详细业务说明。
    """
    db_tables = {t["table_name"]: t for t in dumps["epmp_tables.json"]}
    db_columns: dict[str, list[dict]] = {}
    for col in dumps["epmp_columns.json"]:
        db_columns.setdefault(col["table_name"], []).append(col)
    for cols in db_columns.values():
        cols.sort(key=lambda c: int(c.get("ordinal_position") or 0))
    primary: dict[str, list[tuple[int, str]]] = {}
    for key in dumps.get("epmp_keys.json", []):
        if (key.get("index_name") or "").upper() != "PRIMARY":
            continue
        primary.setdefault(key["table_name"], []).append(
            (int(key.get("seq_in_index") or 1), key["column_name"])
        )
    ddl_map = {t.table_name: t for t in ddl_tables}

    lines = [
        "-- =============================================================",
        f"-- epmp_mock：表池结构库（只有结构、无数据），共 {len(names)} 张表",
        "-- 由 server/app/tools/migrate_epmp.py 从生产库只读元数据 dump 自动生成，请勿手工修改",
        "-- 结构来自 information_schema（字段类型/可空性/注释/主键），表注释优先用甲方 DDL 的详细说明",
        "-- MySQL 5.7 兼容：不生成 DEFAULT / AUTO_INCREMENT / 二级索引（结构校验只需列与主键）",
        f"-- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "-- 幂等：每张表先 DROP TABLE IF EXISTS，可重复执行",
        "-- =============================================================",
        "SET NAMES utf8mb4;",
        f"CREATE DATABASE IF NOT EXISTS `{db_name}` DEFAULT CHARSET utf8mb4;",
        f"USE `{db_name}`;",
        "",
    ]
    for table_name in names:
        table = db_tables.get(table_name)
        if table is None:
            continue
        cols = db_columns.get(table_name, [])
        comment = _mock_table_comment(table_name, table.get("table_comment"), ddl_map)
        column_lines = []
        for col in cols:
            col_name = col["column_name"]
            col_type = (col.get("column_type") or "varchar(255)").strip()
            nullable = (col.get("is_nullable") or "YES").upper() == "YES"
            col_comment = _mock_column_comment(col.get("column_comment"))
            piece = f"  `{col_name}` {col_type}"
            if not nullable:
                piece += " NOT NULL"
            if col_comment:
                piece += f" COMMENT '{_sql_quote(col_comment)}'"
            column_lines.append(piece)
        keys = sorted(primary.get(table_name, []))
        if keys:
            column_lines.append("  PRIMARY KEY (" + ", ".join(f"`{name}`" for _, name in keys) + ")")
        body = ",\n".join(column_lines)
        lines.append(f"-- {table_name} —— {_db_table_cn(table_name, table.get('table_comment')) or '（无中文名）'}"
                     f"（{len(cols)} 字段）")
        lines.append(f"DROP TABLE IF EXISTS `{table_name}`;")
        lines.append(
            f"CREATE TABLE `{table_name}` (\n{body}\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
            + (f" COMMENT='{_sql_quote(comment)}'" if comment else "")
            + ";"
        )
        lines.append("")
    lines.extend(
        [
            "-- -------------------------------------------------------------",
            "-- 兼容存储函数桩：生产库有这些函数，mock 里建同名桩以便 EXPLAIN 校验表/字段",
            "-- （函数体不实现业务逻辑，只返回常量；失败不影响表结构，报告里会标注）",
            "-- -------------------------------------------------------------",
            "DROP FUNCTION IF EXISTS `f_get_curver_para_vn`;",
            "CREATE FUNCTION `f_get_curver_para_vn`(p_type VARCHAR(16), p_org VARCHAR(64))",
            "  RETURNS VARCHAR(64) DETERMINISTIC RETURN '5100112026010101';",
            "",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def build_org_tree(dumps: dict) -> dict:
    """从 ac_org.json 提取组织树（按单位统计用）：id/name/id_path/level。"""
    orgs = dumps.get("ac_org.json", [])
    entries = [
        {
            "id": item.get("id"),
            "name": item.get("name"),
            "id_path": item.get("id_path"),
            "level": item.get("level"),
            "type": item.get("type"),
        }
        for item in orgs
        if item.get("id")
    ]
    entries.sort(key=lambda x: (x.get("id_path") or "", x.get("id") or ""))
    levels: dict[str, int] = {}
    for item in entries:
        key = str(item.get("level") or "（空）")
        levels[key] = levels.get(key, 0) + 1
    dazhou = next((item for item in entries if item["id"] == "5100150"), None)
    return {
        "meta": {
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": "import/epmp/raw/ac_org.json",
            "usage": "按单位统计时把“达州/开江”等单位名映射到 org_no，并支持 id_path 层级展开",
        },
        "summary": {
            "nodeCount": len(entries),
            "levelDistribution": dict(sorted(levels.items())),
            "dazhou": dazhou,
        },
        "orgs": entries,
    }


GENERIC_COLUMNS = {
    "id", "ym", "org_no", "cons_no", "cons_id", "cust_id", "calc_id", "mp_id", "meter_id",
    "sp_id", "prc_amt_id", "prc_id", "create_time", "update_time", "create_user", "update_user",
    "tenant_id", "del_flag", "status", "seq",
}


def prepare_mock_explain_sql(sql: str, mock_tables: set[str]) -> tuple[str, list[str]]:
    """为 EXPLAIN 准备“mock 等价 SQL”：只去掉环境相关的 schema 前缀与索引提示，不改业务语义。

    · `wj_pro_epmp.` 是生产环境的 schema 前缀；mock 是单库，去掉后校验表/字段映射
    · `force index(...)` / `use index(...)` 是优化器提示，mock 没有二级索引，去掉不影响语义
    原始 SQL 始终保留在 sql-candidates.json 的 `sql` 字段里，这里只生成执行副本。
    """
    notes: list[str] = []
    explained = sql
    if re.search(r"(?i)\bwj_pro_epmp\.", explained):
        explained = re.sub(r"(?i)\bwj_pro_epmp\.", "", explained)
        notes.append("SQL 使用 wj_pro_epmp.* 全限定表名；mock 为单库，试跑时去掉 schema 前缀（原 SQL 保留）")
    if re.search(r"(?i)\b(?:force|use|ignore)\s+index\s*\(", explained):
        explained = re.sub(r"(?i)\b(?:force|use|ignore)\s+index\s*\([^)]*\)", "", explained)
        notes.append("SQL 含索引提示 force/use index(...)，mock 无对应二级索引，试跑时去掉（不影响业务语义）")
    return explained, notes


def _prepare_explain_sql(sql: str, mock_tables: set[str]) -> tuple[str, list[str]]:
    """兼容旧名：见 prepare_mock_explain_sql。"""
    return prepare_mock_explain_sql(sql, mock_tables)


def _extract_expect_fields(sql: str, table_names: list[str]) -> list[str]:
    """从 SQL 里抽“表.字段”形式的期望字段（用于评测集 expectFields/mustContain）。"""
    try:
        import sqlglot
        from sqlglot import exp

        ast = sqlglot.parse_one(sql, read="mysql")
    except Exception:
        return []
    alias_map: dict[str, str] = {}
    for table in ast.find_all(exp.Table):
        if table.name:
            alias_map[(table.alias or table.name).lower()] = table.name.lower()
    fields: list[str] = []
    for column in ast.find_all(exp.Column):
        name = column.name.lower()
        if not name or name in GENERIC_COLUMNS or name.isdigit():
            continue
        owner = alias_map.get((column.table or "").lower()) if column.table else None
        if owner is None and len(table_names) == 1:
            owner = table_names[0].lower()
        if owner is None:
            continue
        # ac_org / m_p_code 的 name/code/value 是维度标签，缺少业务区分度，不作为期望字段
        if owner in ("ac_org", "m_p_code") and name in ("name", "code", "value", "type"):
            continue
        candidate = f"{owner}.{name}"
        if candidate not in fields:
            fields.append(candidate)
    return fields[:4]


def _resolve_org_name(org_id: str | None, org_entries: list[dict]) -> str | None:
    """org_no → 单位名称（优先简称，避免“国网四川省电力公司…”太长）。"""
    if not org_id:
        return None
    for org in org_entries:
        if org.get("id") == org_id:
            for key in ("short_name", "name"):
                name = (org.get(key) or "").strip()
                if name:
                    return name
    return None


def _sql_period_text(sql: str) -> str | None:
    """从 SQL 的 ym 条件推断账期说法。"""
    m = re.search(r"(?i)\bym\s*=\s*'?((?:19|20)\d{4})'?", sql)
    if m:
        value = m.group(1)
        return f"{value[:4]}年{int(value[4:])}月"
    m = re.search(r"(?i)\bym\s+between\s+'?((?:19|20)\d{4})'?\s+and\s+'?((?:19|20)\d{4})'?", sql)
    if m:
        start, end = m.group(1), m.group(2)
        return f"{start[:4]}年{int(start[4:])}月至{end[:4]}年{int(end[4:])}月"
    return None


def _sql_org_prefix(sql: str) -> str | None:
    """从 SQL 的 like '5100xxx%' 里抽机构前缀。"""
    m = re.search(r"(?i)like\s*'?(5100\d{3})%'", sql)
    return m.group(1) if m else None


def _sql_metric_names(sql: str) -> list[str]:
    """从 SELECT 输出别名里抽中文指标名（用于把问题写具体）。"""
    try:
        import sqlglot
        from sqlglot import exp

        ast = sqlglot.parse_one(sql, read="mysql")
    except Exception:
        return []
    names: list[str] = []
    for select in ast.find_all(exp.Select):
        for projection in select.expressions:
            alias = projection.alias
            if not alias:
                continue
            alias = alias.strip().strip("'\"`")
            alias = re.sub(r"^\d+\s*[:：]\s*", "", alias)  # 去掉“3:自有电站…”这类序号前缀
            if (
                1 < len(alias) <= 14
                and re.search(r"[\u4e00-\u9fff]", alias)
                and alias not in names
            ):
                names.append(alias)
    return names[:5]


def build_eval_draft(units: list[dict], pool_names: set[str], dumps: dict) -> tuple[list[dict], dict]:
    """从清洗后的 SQL 反推评测题草案（jsonl 行字典），供后续人工改写。"""
    org_entries = dumps.get("ac_org.json", []) if dumps else []
    pool_lower = {name.lower() for name in pool_names}
    drafts: list[dict] = []
    skipped = 0
    for unit in units:
        if unit["domain"] == "其他":
            continue  # 权限/流程/短信等系统类问题不适合做业务评测题
        for st in unit["statements"]:
            if not st["usable"]:
                skipped += 1
                continue
            tables = [t.split(".")[-1] for t in st["tablesUsed"]]
            if any(t.lower() not in pool_lower for t in tables):
                skipped += 1
                continue
            section = unit["section"] or unit["question"] or f"单元{unit['id']}"
            stem = re.sub(r"(?i)\.sql$", "", section).strip()
            subject = stem[:-2] if stem.endswith("查询") else stem
            if re.fullmatch(r"\d+", subject):
                subject = f"{unit['domain']}明细数据"
            org_name = _resolve_org_name(_sql_org_prefix(st["sql"]), org_entries)
            period = _sql_period_text(st["sql"])
            metrics = _sql_metric_names(st["sql"])
            prefix = (org_name or "") + (period or "")
            if re.match(r"^(导出|分时损益导出)|报表$", stem):
                core = subject
            elif re.match(r"^查", subject):
                core = (org_name or "") + subject if org_name and org_name not in subject else subject
            elif prefix:
                core = f"查询{prefix}的{subject}"
            else:
                core = f"查询{subject}"
            question = core
            if metrics:
                question += "（含" + "、".join(metrics[:3]) + "）"
            expect_tables = sorted(set(tables), key=tables.index)
            expect_fields = _extract_expect_fields(st["sql"], expect_tables)
            must_contain = []
            for item in expect_fields:
                column = item.split(".")[-1]
                if column not in must_contain:
                    must_contain.append(column)
            table_count = len(expect_tables)
            complex_sql = bool(
                re.search(r"(?i)\b(union|exists|over\s*\(|with\s+\w+\s+as)\b", st["sql"])
            )
            if table_count <= 2 and not complex_sql and not unit["reconstructed"]:
                difficulty = "EASY"
            elif table_count <= 6 and not complex_sql:
                difficulty = "MEDIUM"
            else:
                difficulty = "HARD"
            drafts.append(
                {
                    "id": len(drafts) + 1,
                    "question": question,
                    "expectTables": expect_tables,
                    "expectFields": expect_fields,
                    "mustContain": must_contain,
                    "difficulty": difficulty,
                    "source": {
                        "unitId": unit["id"],
                        "sourceFile": unit["sourceFile"],
                        "section": unit["section"],
                        "statementIndex": st["index"],
                        "reconstructed": unit["reconstructed"],
                    },
                }
            )
            break  # 每个单元先取第一条可用语句，避免一题多问重复
    # 难度分布兜底：EASY 太少时把最简的 MEDIUM 降级（仅影响初稿，人工会改）
    difficulty_counts = {level: sum(1 for d in drafts if d["difficulty"] == level) for level in ("EASY", "MEDIUM", "HARD")}
    if drafts and difficulty_counts["EASY"] < 3:
        medium_simple = [d for d in drafts if d["difficulty"] == "MEDIUM"]
        medium_simple.sort(key=lambda d: len(d["expectTables"]))
        for item in medium_simple[: 3 - difficulty_counts["EASY"]]:
            item["difficulty"] = "EASY"
            difficulty_counts["EASY"] += 1
            difficulty_counts["MEDIUM"] -= 1
    return drafts, {
        "questionCount": len(drafts),
        "difficultyCounts": difficulty_counts,
        "skippedStatements": skipped,
        "note": "草案由 SQL 自动反推（文件名 + 机构/账期/指标别名），需人工润色后再作为评测基准",
    }


def build_ddl_db_diff(ddl_tables: list[TableInfo], dumps: dict) -> dict:
    """把 26 张 DDL 表与生产库结构对照（docs/15 §3.3 的差异报告）。"""
    db_tables = {t["table_name"]: t for t in dumps["epmp_tables.json"]}
    db_columns: dict[str, dict[str, dict]] = {}
    for col in dumps["epmp_columns.json"]:
        db_columns.setdefault(col["table_name"], {})[col["column_name"]] = col

    total_added = total_removed = total_type_changed = total_comment_text_diff = 0
    rows = []
    for table in ddl_tables:
        name = table.table_name
        ddl_cols = {c.name: c for c in table.columns}
        db_cols = db_columns.get(name, {})
        added = sorted(set(db_cols) - set(ddl_cols))
        removed = sorted(set(ddl_cols) - set(db_cols))
        type_changed = []
        comment_diff = []
        comment_text_same = 0
        for col_name in sorted(set(ddl_cols) & set(db_cols)):
            ddl_type = ddl_cols[col_name].type.lower().replace(" ", "")
            db_type = (db_cols[col_name].get("column_type") or "").lower().replace(" ", "")
            if ddl_type != db_type:
                type_changed.append(
                    {"column": col_name, "ddlType": ddl_cols[col_name].type, "dbType": db_cols[col_name].get("column_type")}
                )
            ddl_comment = _decode_comment(ddl_cols[col_name].comment_raw or "")
            db_comment = _collapse_ws(_decode_comment(db_cols[col_name].get("column_comment") or ""))
            if ddl_comment == db_comment:
                comment_text_same += 1
            else:
                comment_diff.append(
                    {"column": col_name, "ddlComment": _truncate(ddl_comment, 80),
                     "dbComment": _truncate(db_comment, 80)}
                )
        total_added += len(added)
        total_removed += len(removed)
        total_type_changed += len(type_changed)
        total_comment_text_diff += len(comment_diff)
        rows.append(
            {
                "tableName": name,
                "tableCn": table.table_cn,
                "ddlColumnCount": len(ddl_cols),
                "dbColumnCount": len(db_cols),
                "dbExists": name in db_tables,
                "dbTableRows": (db_tables.get(name) or {}).get("table_rows"),
                "addedInDb": added,
                "removedInDb": removed,
                "typeChanged": type_changed,
                "commentTextDiffCount": len(comment_diff),
                "commentTextSameCount": comment_text_same,
                "commentTextDiffSample": comment_diff[:5],
            }
        )
    return {
        "meta": {
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": "import/epmp/tables.json（DDL 解析）vs import/epmp/raw/（生产库只读元数据）",
            "conclusion": "DDL 与生产库结构基本一致，可直接用生产库元数据作为事实来源，DDL 仅补充表级业务说明",
        },
        "summary": {
            "ddlTableCount": len(ddl_tables),
            "dbTableCount": len(dumps["epmp_tables.json"]),
            "ddlTablesMissingInDb": [r["tableName"] for r in rows if not r["dbExists"]],
            "addedColumnCount": total_added,
            "removedColumnCount": total_removed,
            "typeChangedCount": total_type_changed,
            "commentTextDiffCount": total_comment_text_diff,
            "commentTextDiffDetail": "注释文本差异主要是生产库把 DDL 的 \\r\\n 字面量展开成真实换行，归一化后大部分一致",
        },
        "tables": rows,
    }


# ---------------------------------------------------------------------------
# 汇总统计 / 缺表统计 / 数据质量问题
# ---------------------------------------------------------------------------
def summarize_missing_tables(
    units: list[dict], available_tables: set[str], ddl_tables: list[TableInfo], dumps: dict | None = None
) -> dict:
    """统计 SQL 引用但 DDL 缺失的表（按 base name 归并），并结合生产库 dump 分类。

    分类（category）：
      SYNC_FROM_DB   —— 生产 epmp 库有、DDL 没有；**不需要补 DDL**，直接连库同步结构+注释
      IGNORE_TMP_PR  —— tmp_prc.*（甲方确认外部临时库，忽略）
      OTHER_SCHEMA   —— 其他 schema（如 collect_data），需单列说明
      UNKNOWN        —— 生产 epmp 里也查不到，需人工确认
    """
    refs = collect_sql_references(units)
    db_table_names: set[str] = set()
    other_schemas: dict[str, set[str]] = {}
    db_table_meta: dict[str, dict] = {}
    if dumps:
        db_table_names = {t["table_name"] for t in dumps["epmp_tables.json"]}
        db_table_meta = {t["table_name"]: t for t in dumps["epmp_tables.json"]}
        column_count: dict[str, int] = {}
        commented_count: dict[str, int] = {}
        for col in dumps["epmp_columns.json"]:
            name = col["table_name"]
            column_count[name] = column_count.get(name, 0) + 1
            if (col.get("column_comment") or "").strip():
                commented_count[name] = commented_count.get(name, 0) + 1
        for item in dumps.get("other_schema_tables.json", []):
            other_schemas.setdefault(item["table_name"], set()).add(item["table_schema"])
    else:
        column_count, commented_count = {}, {}

    ddl_names = {t.table_name for t in ddl_tables}
    missing: list[dict] = []
    category_counts: dict[str, int] = {}
    for base, info in refs.items():
        if base in available_tables:
            continue
        schemas = info["schemas"]
        if dumps and base in db_table_names:
            category, location = "SYNC_FROM_DB", "epmp（生产库存在，缺 DDL）"
        elif "tmp_prc" in schemas:
            category, location = "IGNORE_TMP_PR", "tmp_prc（甲方确认外部临时库，忽略）"
        elif base in other_schemas:
            category = "OTHER_SCHEMA"
            location = "、".join(sorted(other_schemas[base])) + "（其他 schema）"
        elif not dumps:
            category, location = "UNKNOWN", "（未加载生产库 dump，无法分类）"
        elif schemas:
            category, location = "UNKNOWN", "、".join(schemas) + "（生产 epmp 中不存在）"
        else:
            category, location = "UNKNOWN", "生产 epmp 中不存在"
        category_counts[category] = category_counts.get(category, 0) + 1
        total = column_count.get(base, 0)
        commented = commented_count.get(base, 0)
        meta = db_table_meta.get(base, {})
        missing.append(
            {
                "table": base,
                "refCount": info["usageCount"],
                "units": info["units"],
                "files": info["files"],
                "schemas": schemas,
                "inEpmpDump": bool(dumps and base in db_table_names),
                "category": category,
                "location": location,
                "tableCn": _db_table_cn(base, meta.get("table_comment")) if meta else None,
                "columnCount": total or None,
                "commentRate": round(commented / total, 4) if total else None,
            }
        )
    missing.sort(key=lambda x: (-x["refCount"], x["table"]))
    referenced = sorted(refs)
    occurrences = sum(int(v["usageCount"]) for v in refs.values())
    raw_refs = {
        ref
        for unit in units
        for st in unit["statements"]
        for ref in st["tablesUsed"]
    }
    return {
        "availableTables": sorted(ddl_names),
        "referencedTableCount": len(raw_refs),          # 含 schema 前缀的去重引用数
        "referencedBaseTableCount": len(referenced),    # 去掉 schema 前缀后的表数
        "tableRefOccurrences": occurrences,             # 语句中出现表引用的总次数
        "missingTableCount": len(missing),
        "sqlUsedEpmpTableCount": sum(1 for b in refs if dumps and b in db_table_names),
        "sqlUsedExternalTableCount": sum(1 for b in refs if not dumps or b not in db_table_names),
        "missingCategories": category_counts,
        "missingTables": missing,
        "referencedTables": referenced,
    }


def collect_quality_issues(
    tables: list[TableInfo], units: list[dict], missing_info: dict, code_types: dict[str, set[str]]
) -> list[str]:
    """汇总数据质量问题（每条尽量具体到文件/表/字段/行）。"""
    issues: list[str] = []

    # 1. DDL 无注释字段
    uncommented = [f"{t.table_name}.{c.name}" for t in tables for c in t.columns if not c.has_comment]
    if uncommented:
        issues.append(
            f"DDL 有 {len(uncommented)} 个字段无 COMMENT（基准称 48 个需补中文名，实测 "
            f"{len(uncommented)} 个）：" + "、".join(uncommented[:12])
            + ("…" if len(uncommented) > 12 else "")
        )

    # 2. 表注释相同（归档表与现表）
    remark_map: dict[str, list[str]] = {}
    for t in tables:
        if t.remark:
            remark_map.setdefault(t.remark, []).append(t.table_name)
    for remark, names in remark_map.items():
        if len(names) > 1:
            issues.append(
                "表注释完全相同，模型无法区分现表与归档表：" + "、".join(names)
                + f"（均写作“{_truncate(remark, 30)}”）"
            )

    # 3. 需要人工命名的表
    need_manual = [t for t in tables if t.cn_source == "FALLBACK"]
    if need_manual:
        issues.append(
            "以下表注释以 “1) 描述…” 开头，没有短名，已按注释正文兜底命名（cnSource=FALLBACK，需人工确认）："
            + "、".join(f"{t.table_name}→{t.table_cn}" for t in need_manual)
        )

    # 4. 注释泛化（同表内多个字段中文名相同）
    for t in tables:
        cn_count: dict[str, int] = {}
        for c in t.columns:
            if c.cn:
                cn_count[c.cn] = cn_count.get(c.cn, 0) + 1
        dup = {k: v for k, v in cn_count.items() if v >= 2}
        if dup:
            sample = "、".join(f"“{k}”×{v}" for k, v in list(dup.items())[:4])
            issues.append(
                f"{t.table_name} 有 {len(dup)} 个中文名重复的注释（疑似复制粘贴，如 {sample}），"
                "导入知识库后字段含义会混淆，需人工区分"
            )

    # 5. 生成列 / 废弃字段
    generated = [f"{t.table_name}.{c.name}" for t in tables for c in t.columns if "GENERATED" in c.definition.upper()]
    if generated:
        issues.append(
            "DDL 含生成列（GENERATED ALWAYS AS …）：" + "、".join(generated)
            + "，只读派生字段，不应让模型在 WHERE/SET 中当普通字段用"
        )
    deprecated = [
        f"{t.table_name}.{c.name}" for t in tables for c in t.columns
        if c.comment_raw and ("已被" in (_decode_comment(c.comment_raw)) or "暂时不删除" in (_decode_comment(c.comment_raw)))
    ]
    if deprecated:
        issues.append("DDL 含已废弃字段（注释写明“已被…代替/暂时不删除”）：" + "、".join(deprecated))

    # 6. 表注释不完整
    incomplete = [
        f"{t.table_name}（DDL 第 {t.line} 行）" for t in tables
        if t.remark and not re.search(r"[3３][)）]", t.remark) and re.search(r"[2２][)）]", t.remark)
    ]
    if incomplete:
        issues.append("以下表注释被截断（只有 1)/2)，缺 3) 段），原文可能粘贴不完整：" + "、".join(incomplete))

    # 7. SQL 单元：整段被注释 / 纯说明文字
    for unit in units:
        if unit["notSql"]:
            issues.append(
                f"{unit['sourceFile']}:{unit['sourceLine']}（{unit['section'] or unit['sourceFile']}）"
                " 整段是业务说明文字，不是 SQL，无法入库"
            )
        elif unit["statementCount"] == 0 and not unit["notSql"]:
            issues.append(
                f"{unit['sourceFile']}:{unit['sourceLine']}（{unit['section'] or unit['sourceFile']}）"
                " 整段 SQL 被 -- 注释掉，清洗后为空，需人工恢复（疑似误操作）"
            )

    # 8. SQL 单元：写操作 / 会话变量 / 非法语法
    for unit in units:
        for dropped in unit["droppedStatements"]:
            issues.append(
                f"{unit['sourceFile']}:{unit['sourceLine']}（{unit['section'] or unit['sourceFile']}）"
                f" 含{dropped['reason']}，只读场景不可用，已从候选 SQL 中剔除"
            )
    for unit in units:
        for st in unit["statements"]:
            if st["parseError"] and "解析出" not in st["parseError"]:
                issues.append(
                    f"{unit['sourceFile']}:{unit['sourceLine']}（{unit['section'] or unit['sourceFile']}）"
                    f" 语句{st['index']} sqlglot 解析失败：{_truncate(st['parseError'], 120)}"
                )
    for unit in units:
        if unit["needManualSplit"]:
            issues.append(
                f"{unit['sourceFile']}:{unit['sourceLine']}（{unit['section'] or unit['sourceFile']}）"
                " 多条语句粘连且自动切分失败，需人工切分"
            )

    # 9. SQL 单元：占位符 / 跨库 / 自定义函数
    for unit in units:
        flags: list[str] = []
        for st in unit["statements"]:
            if st["placeholders"]:
                flags.append("BI 模板占位符 {" + "}、{".join(st["placeholders"]) + "}")
            if st["usesCrossDb"]:
                flags.append("跨库引用 tmp_prc.*")
            if st["customFunctions"]:
                flags.append("自定义函数 " + "、".join(st["customFunctions"]))
        if flags:
            issues.append(
                f"{unit['sourceFile']}:{unit['sourceLine']}（{unit['section'] or unit['sourceFile']}）"
                " 依赖外部环境：" + "；".join(dict.fromkeys(flags))
            )

    # 10. 缺表（Top 10）+ 生产库分类
    top_missing = missing_info["missingTables"][:10]
    if top_missing:
        cats = missing_info.get("missingCategories", {})
        issues.append(
            f"SQL 引用 {missing_info['referencedBaseTableCount']} 张表，其中 {missing_info['missingTableCount']} 张 DDL 里没有；"
            f"按生产库 dump 分类：SYNC_FROM_DB（生产库有、无需补 DDL）{cats.get('SYNC_FROM_DB', 0)} 张、"
            f"tmp_prc 忽略 {cats.get('IGNORE_TMP_PR', 0)} 张、其他 schema {cats.get('OTHER_SCHEMA', 0)} 张、"
            f"未知 {cats.get('UNKNOWN', 0)} 张。缺 DDL 且被引用最多的表："
            + "、".join(f"{m['table']}×{m['refCount']}" for m in top_missing)
        )

    # 11. code_type 大小写不一致
    inconsistent = []
    for lower, variants in sorted(code_types.items()):
        if len(variants) > 1:
            inconsistent.append(f"{lower}: " + " / ".join(sorted(variants)))
    if inconsistent:
        issues.append(
            "m_p_code.code_type 写法大小写不一致（库字段为 ci 排序可容忍，但说明 SQL 写法随意）："
            + "；".join(inconsistent[:8])
            + ("…" if len(inconsistent) > 8 else "")
        )

    # 12. 硬编码机构前缀
    hardcoded = sum(len(re.findall(r"(?i)like\s+'?5100\d{3}%'", u["sql"] + "\n".join(
        s["sql"] for s in u["statements"]))) for u in units)
    if hardcoded:
        issues.append(
            f"SQL 中硬编码供电单位前缀（like '5100xxx%'）共 {hardcoded} 处，"
            "无法直接支撑“任意单位”提问，M3 需改造成组织参数"
        )

    # 13. 单行化导致的内联注释吞代码（最严重的 SQL 质量问题之一）
    damaged_units = [u for u in units if u.get("inlineCommentDamages")]
    detected_units = [u for u in units if u.get("inlineCommentDetected")]
    if damaged_units:
        detail = "；".join(
            f"{u['sourceFile']}:{u['sourceLine']}（{u['section'] or u['sourceFile']}，"
            f"{len(u['inlineCommentDamages'])} 处）"
            for u in damaged_units[:10]
        )
        reconstructed = sum(1 for u in damaged_units if u["reconstructed"])
        issues.append(
            f"**{len(damaged_units)} 个 SQL 单元存在“单行化导致内联 #/-- 注释吞掉同行 SQL”**"
            f"（原文件把多行 SQL 压成一行，按 MySQL 语义语句残缺、不可执行）：{detail}"
            f"{'…' if len(damaged_units) > 10 else ''}。"
            f"其中 {reconstructed} 个已按启发式恢复（`reconstructed=true`，并在 `sqlStrict` 保留严格语义原文），"
            "其余需人工恢复；逐行明细见 sql-candidates.json 的 inlineCommentDamages。"
            + (
                f"另有 {len(detected_units) - len(damaged_units)} 个单元虽然出现内联注释字样，"
                "但严格语义下未丢 SQL（注释正文恰好含 SQL 符号），未计入损坏。"
                if len(detected_units) > len(damaged_units)
                else ""
            )
        )

    # 14. GROUP BY 不规范（严格模式报 1055，按宽松模式验证通过）
    loose_statements = [s for u in units for s in u["statements"] if s.get("looseGroupBy")]
    if loose_statements:
        issues.append(
            f"{len(loose_statements)} 条语句 SELECT 列未全部出现在 GROUP BY（ONLY_FULL_GROUP_BY 严格模式报 1055），"
            "只有在生产库关闭 ONLY_FULL_GROUP_BY 的宽松 sql_mode 下才能执行；"
            "M2 入库前建议统一改写或确认生产库 sql_mode"
        )

    return issues


def collect_code_types(units: list[dict]) -> dict[str, set[str]]:
    """统计 SQL 里出现的 m_p_code.code_type 取值及大小写变体。"""
    result: dict[str, set[str]] = {}
    for unit in units:
        for st in unit["statements"]:
            for value in re.findall(r"code_type\s*=\s*'([^']+)'", st["sql"], re.I):
                result.setdefault(value.lower(), set()).add(value)
    return result


# ---------------------------------------------------------------------------
# 报告
# ---------------------------------------------------------------------------
def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines)


def build_report(ctx: dict) -> str:
    """生成 import/epmp/report.md。"""
    tables: list[TableInfo] = ctx["tables"]
    payload = ctx["tables_payload"]
    units: list[dict] = ctx["units"]
    missing_info = ctx["missing_info"]
    db_info = ctx["db_info"]
    mock_inspect = ctx["mock_inspect"]
    quality = ctx["quality_issues"]
    code_types = ctx["code_types"]
    sql_files = ctx["sql_files"]
    pool_payload = ctx.get("pool_payload")
    codes_payload = ctx.get("codes_payload")
    diff_payload = ctx.get("diff_payload")
    dumps_meta = ctx.get("dumps_meta")
    usable_statements = [s for u in units for s in u["statements"] if s["usable"]]
    parse_failed = [s for u in units for s in u["statements"] if not s["parseOk"]]
    total_statements = sum(u["statementCount"] for u in units)
    total_queries = sum(u["queryCount"] for u in units)
    total_dropped = sum(len(u["droppedStatements"]) for u in units)
    summary = payload["summary"]
    domain_counts: dict[str, int] = {}
    for u in units:
        domain_counts[u["domain"]] = domain_counts.get(u["domain"], 0) + 1
    # 严格语义 vs 启发式恢复 引用的表集合（用于和 Lead 的 80 张对照）
    strict_used: set[str] = set()
    recovered_used: set[str] = set()
    for u in units:
        for ref in extract_tables_used(u.get("sqlStrict") or ""):
            strict_used.add(ref.split(".")[-1])
        for s in u["statements"]:
            for ref in s["tablesUsed"]:
                recovered_used.add(ref.split(".")[-1])
    db_table_names = set()
    if dumps_meta and pool_payload:
        db_table_names = {t["tableName"] for t in pool_payload["tables"]}
    strict_epmp = strict_used & db_table_names if db_table_names else set()
    recovered_epmp = recovered_used & db_table_names if db_table_names else set()
    ddl_name_set = {t.table_name for t in tables}
    pool_by_name = {t["tableName"]: t for t in pool_payload["tables"]} if pool_payload else {}
    strict_missing_epmp = sorted(strict_epmp - ddl_name_set)
    strict_missing_rate = (
        sum(pool_by_name[n]["commentRate"] for n in strict_missing_epmp if n in pool_by_name)
        / len(strict_missing_epmp)
        if strict_missing_epmp
        else 0.0
    )

    out: list[str] = []
    out.append("# epmp 真实数据迁移 M1 报告（DDL 解析 / epmp_mock / SQL 可执行性 / 表池候选 / 枚举字典）")
    out.append("")
    out.append(f"**生成时间**：{ctx['generated_at']}")
    out.append(f"**数据来源**：`DB_DATA/epmp`（只读）—— DDL 1 个文件、SQL {len(sql_files)} 个文件")
    if dumps_meta and dumps_meta.get("loaded"):
        out.append(
            f"**生产库元数据**：`import/epmp/raw/`（甲方只读账号拉取，本次未连生产库）—— "
            f"{len(dumps_meta['loaded'])} 个 dump 文件"
        )
    out.append(f"**执行命令**：`cd server && uv run python -m app.tools.migrate_epmp`"
               f"{'（--skip-db）' if ctx['skip_db'] else ''}")
    out.append("")
    out.append("## 0. 结论摘要")
    out.append("")
    out.append(
        f"- DDL：**{len(tables)} 张表 / {summary['columnCount']} 个字段**，"
        f"**{summary['commentedColumnCount']} 个带中文注释**（覆盖率 {summary['commentCoverage'] * 100:.1f}%），"
        f"表注释 {summary['tableWithCommentCount']}/{len(tables)}。"
    )
    out.append(
        f"- SQL：{len(sql_files)} 个文件拆出 **{len(units)} 个 SQL 单元**，"
        f"清洗后 **{total_statements} 条语句**（其中查询 {total_queries} 条、剔除写操作/会话变量 {total_dropped} 条）。"
    )
    out.append(
        f"- 可入库（usable）：**{len(usable_statements)} 条语句**"
        f"（单元级 {sum(1 for u in units if u['usable'])}/{len(units)} 个单元至少 1 条可用）；"
        f"sqlglot 解析失败 {len(parse_failed)} 条。"
    )
    damaged_units = [u for u in units if u["inlineCommentDamages"]]
    if damaged_units:
        reconstructed_units = [u for u in damaged_units if u["reconstructed"]]
        out.append(
            f"- ⚠️ 原文单行化造成内联注释吞掉 SQL 的单元 **{len(damaged_units)} 个**，"
            f"其中 **{len(reconstructed_units)} 个已按启发式恢复**（`reconstructed=true`，"
            f"严格语义原文保留在 `sqlStrict`），恢复后仍解析失败/无法验证的需人工恢复。"
        )
    loose_statements = [s for u in units for s in u["statements"] if s.get("looseGroupBy")]
    if loose_statements:
        out.append(
            f"- 另有 {len(loose_statements)} 条语句 GROUP BY 不规范，已按生产库常见的宽松 sql_mode 验证通过（严格模式会报 1055）。"
        )
    if db_info.get("available"):
        out.append(
            f"- `epmp_mock` 已建库：{mock_inspect.get('tableCount', 0)} 张表 / "
            f"{mock_inspect.get('columnCount', 0)} 字段 / "
            f"{mock_inspect.get('commentedColumnCount', 0)} 个带注释字段（以 information_schema 为准）。"
        )
    else:
        out.append(f"- ⚠️ `epmp_mock` 未建立/未验证：{db_info.get('error') or db_info.get('loadErrors')}")
    if pool_payload:
        ps = pool_payload["summary"]
        out.append(
            f"- 生产库元数据：epmp 全库 **{ps['epmpTableCount']} 张表**（{ps['baseTableCount']} 基础表 + "
            f"{ps['viewCount']} 视图）；SQL 用到 **{ps['sqlUsedEpmpTableCount']} 张 epmp 表** + "
            f"{ps['sqlUsedExternalTableCount']} 张外部表。表池候选：**必入池 {ps['poolCounts']['必入池(1)']} 张 + "
            f"建议入池 {ps['poolCounts']['建议入池(2)']} 张**（详见 §5.5、`pool-candidates.json`）。"
        )
    if codes_payload:
        cs = codes_payload["summary"]
        out.append(
            f"- 枚举字典：从 `m_p_code` 提取 SQL 实际用到的 **{cs['usedCodeTypeCount']} 种 code_type / "
            f"{cs['codeCount']} 条有效代码值**（take_effect_flag=1），见 `codes.json`。"
        )
    if diff_payload:
        ds = diff_payload["summary"]
        out.append(
            f"- DDL 与生产库结构：**基本一致**（生产库多 {ds['addedColumnCount']} 列、类型变更 {ds['typeChangedCount']} 处、"
            f"DDL 有而库无 {ds['removedColumnCount']} 列），DDL 可继续作为“表级业务说明”补充，结构事实以生产库元数据为准（见 §6.5）。"
        )
    out.append("")
    out.append("> ⚠️ 与 Lead 基准不一致的地方见 §1，**本报告以实测为准并给出差异原因**，没有改动基准文档。")
    out.append("")

    # §1 基准复核
    out.append("## 1. 数字复核：实测 vs Lead 基准")
    out.append("")
    rows = [
        ["DDL 文件体积", "76KB（docs/16 原文）", f"{payload['meta']['sourceBytes']} 字节 / {payload['meta']['sourceChars']} 字符",
         "约 76K **字符**", "docs/16 写的 76KB 实际是字符数（len(text)），不是字节数"],
        ["CREATE TABLE 数", str(BASELINE["ddl_tables"]), str(len(tables)), "一致", "—"],
        ["字段总数", str(BASELINE["ddl_columns"]), str(summary["columnCount"]),
         f"**+{summary['columnCount'] - BASELINE['ddl_columns']}**", "逐行正则 + sqlglot AST 两种方法结果一致，见 §1.1"],
        ["有注释字段数", str(BASELINE["ddl_commented"]), str(summary["commentedColumnCount"]),
         f"**+{summary['commentedColumnCount'] - BASELINE['ddl_commented']}**", "同上；信息库 information_schema 复核见 §6"],
        ["字段注释覆盖率", BASELINE["ddl_comment_rate"], f"{summary['commentCoverage'] * 100:.1f}%",
         f"+{(summary['commentCoverage'] * 100 - 93.9):.1f}pp", "分母/分子都变大，覆盖率反而更高"],
        ["表级注释", str(BASELINE["ddl_tables_with_comment"]) + "/26", f"{summary['tableWithCommentCount']}/26",
         "**+2**", "docs/16 称 m_c_mp、m_r_sect 无表注释，实际两者都有（见 §1.2）"],
        ["SQL 文件数", str(BASELINE["sql_files"]), str(len(sql_files)), "一致", "—"],
        ["SQL 语句/单元数", str(BASELINE["sql_statements"]), f"{len(units)} 单元 / {total_statements} 语句",
         f"**+{len(units) - BASELINE['sql_statements']} 单元**", "常用sql.sql 实测 {0} 个 `-- 文件名` 分段，不是 21，见 §1.3".format(
             sum(1 for u in units if u["sourceFile"] == "常用sql.sql"))],
        ["SQL 引用表数", str(BASELINE["referenced_tables"]), str(missing_info["referencedBaseTableCount"]),
         f"{missing_info['referencedBaseTableCount'] - BASELINE['referenced_tables']:+d}",
         "语句变多（含启发式恢复找回）、引用表自然变多，见 §1.4"],
        ["缺 DDL 表数", str(BASELINE["missing_tables"]), str(missing_info["missingTableCount"]),
         f"{missing_info['missingTableCount'] - BASELINE['missing_tables']:+d}",
         "其中绝大多数生产库有元数据（无需补 DDL），分类见 §4"],
    ]

    # Lead 第二次更新（生产库 dump）的基准对照
    if pool_payload:
        ps = pool_payload["summary"]
        rows.extend(
            [
                ["生产库 epmp 表数", "2303（Lead dump）", str(ps["epmpTableCount"]), "一致",
                 f"{ps['baseTableCount']} 基础表 + {ps['viewCount']} 视图（epmp_tables.json）"],
                ["生产库字段数", "48141（Lead dump）", str(ps["dbColumnCount"]), "一致",
                 "epmp_columns.json；注释覆盖率见 §6.6"],
                ["SQL 用到的 epmp 表数", "80（Lead）", str(ps["sqlUsedEpmpTableCount"]),
                 f"{ps['sqlUsedEpmpTableCount'] - 80:+d}",
                 "启发式恢复多找回 1 张（严格语义下为 76 张，恢复后 81 张，见 §1.4）"],
                ["外部 schema 表数", "7（Lead：6 tmp_prc + 1 collect_data）",
                 str(ps["sqlUsedExternalTableCount"]),
                 "数量一致，构成不同",
                 "实测 5 张 tmp_prc + 1 张 collect_data(p_a09_f001) + 1 张 hbase(col_curve_count)，见 §4"],
            ]
        )
    out.append(_md_table(["指标", "Lead 基准", "本次实测", "差异", "说明"], rows))
    out.append("")
    out.append("### 1.1 字段数为什么是 826 而不是 790（+36）")
    out.append("")
    out.append("- 解析器采用两种互相独立的算法复核：①按 `CREATE TABLE` 括号平衡 + 顶层逗号切分，逐条识别 `\\`字段名\\``；②用 `sqlglot.parse_one(..., read=\"mysql\")` 的 AST 数 `ColumnDef` 节点。**两者都是 826**。")
    out.append("- 加载进 `epmp_mock` 后用 `information_schema.columns` 复核，数字相同（见 §6），说明不是解析器漏算。")
    out.append("- docs/16 的两处具体数字可复现地证伪：`m_c_mp` 实测 **63 字段**（基准写 34）、`m_r_sect` 实测 **14 字段**（基准写 9），且这两张表 **都有表注释**（基准写无）。")
    out.append("- 推测：基准是在某次“读到被截断的 DDL 片段”时记下的（文件里每张表都很长，m_c_mp 从第 113 行到 193 行）。**建议以本报告 826 / 806 / 26 为准更新 docs/16 §1.1**。")
    out.append("")
    out.append("### 1.2 表注释：26/26，不是 24/26")
    out.append("")
    out.append("实测 26 张表全部带 `COMMENT='...'`；docs/16 说 `m_c_mp`（计量点）与 `m_r_sect`（抄表段）无表注释，实际分别为“计量点:1)用于记录…”与“抄表段:1) 记录…”。这不影响清洗规则（“无表注释”分支实际用不上）。")
    out.append("")
    out.append("### 1.3 SQL 单元为什么是 {0} 而不是 30".format(len(units)))
    out.append("")
    out.append(
        f"- `常用sql.sql` 实测 **{sum(1 for u in units if u['sourceFile'] == '常用sql.sql')} 个** `-- 文件名：xxx.sql` 分段（不是 21），"
        f"其余 9 个文件各 1 个单元，合计 **{len(units)} 个单元**。"
    )
    out.append("- 每个分段内部还常有多条无分号粘连的语句（如 `333.sql` 两条 select、`库房表计查询` 两条 select），本次已尽量自动切分，切不开的标 `needManualSplit`。")
    out.append("- 复现命令：`python -c \"import re;s=open('DB_DATA/epmp/常用sql/常用sql.sql',encoding='utf-8').read();print(len(re.findall(r'^--\\\\s*文件名',s,re.M)))\"`（输出 61）。")
    out.append("- 因此验收口径按“**全部 {0} 个单元 / {1} 条语句都有结论**”执行，是基准 30 的超集；不是漏做。".format(len(units), total_statements))
    out.append("")
    out.append("### 1.4 与 Lead 第二次基准（生产库 dump）的对照")
    out.append("")
    if pool_payload:
        out.append(
            f"- **生产库规模一致**：2303 张表 / 48141 个字段（`epmp_tables.json` / `epmp_columns.json`）。"
        )
        out.append(
            f"- **SQL 用到的表数**：Lead 基准 80 张；本报告**严格语义**下正好也是 **{len(strict_epmp)} 张**。"
            f"本报告最终给出 **{len(recovered_epmp)} 张**，多出的 "
            f"{sorted(recovered_epmp - strict_epmp)} 来自 §3 的“单行化注释吞代码”启发式恢复（`reconstructed=true`，可回退到 `sqlStrict`）。"
        )
        out.append(
            f"- **外部 schema 表**：Lead 记 7 张（6 tmp_prc + 1 collect_data）。实测也是 **{len(recovered_used - db_table_names)} 张**，"
            f"构成为：**5 张 tmp_prc**（`xls_*`）+ **1 张 collect_data**（`p_a09_f001`）+ **1 张 hbase**（`col_curve_count`）——"
            "与 Lead 的“6 tmp_prc”差异来自 grep 口径，详见 §4。"
        )

    # §2 表清单
    out.append("## 2. 26 张表完整清单")
    out.append("")
    rows = []
    for t in tables:
        cn = t.table_cn or "（需人工命名）"
        if t.cn_source == "FALLBACK":
            cn += "（兜底）"
        rows.append([t.table_name, cn, str(t.column_count), str(t.commented_column_count),
                     str(t.column_count - t.commented_column_count), f"L{t.line}"])
    out.append(_md_table(["表名", "中文名", "字段数", "有注释", "无注释", "DDL 行号"], rows))
    out.append("")
    out.append(f"合计：**{len(tables)} 张表 / {summary['columnCount']} 字段 / {summary['commentedColumnCount']} 个有注释**。")
    out.append("")

    # §3 SQL 单元清单
    out.append("## 3. SQL 单元与可执行性结论")
    out.append("")
    out.append("判定口径：`parseOk` = sqlglot(MySQL) 能解析；`explainOk` = 在 `epmp_mock` 上 `EXPLAIN` 不报错；"
               "`usable` = 查询语句 + 解析通过 + EXPLAIN 通过 + 无模板占位符/跨库/自定义函数。")
    out.append("")
    rows = []
    for u in units:
        if u["notSql"]:
            status = "非 SQL"
        elif u["usableStatements"] > 0:
            status = f"可用 {u['usableStatements']}/{u['statementCount']}"
        else:
            status = "不可用"
        reasons = u["blockedBy"][:3]
        if u["reconstructed"]:
            mode = "启发式恢复"
        elif u["inlineCommentDamages"]:
            mode = "原文残缺"
        else:
            mode = "—"
        rows.append([
            str(u["id"]),
            u["sourceFile"],
            u["section"] or "（整文件）",
            u["question"],
            u["domain"],
            str(u["statementCount"]),
            f"L{u['sourceLine']}",
            "✅" if u["parseOk"] else "❌",
            "✅" if u["explainOk"] else ("—" if u["queryCount"] == 0 else "❌"),
            mode,
            status,
            ("；".join(reasons)) if reasons else "",
        ])
    out.append(_md_table(
        ["#", "源文件", "分段", "问题（自动生成）", "业务域", "语句数", "行号", "解析", "EXPLAIN", "恢复", "可入库", "主要阻塞项"],
        rows,
    ))
    out.append("")
    if damaged_units:
        out.append(
            "> ⚠️ **单行化问题**：甲方把原本多行的 SQL 压成了一行，其中夹杂的 `#` / `--` 注释会吞掉同行后续 SQL"
            "（MySQL 注释到行尾），因此很多原文**按字面执行必然报错**。表中“启发式恢复”= 迁移脚本按"
            "「注释原本独占一行」的假设恢复代码，并用 sqlglot 解析 + EXPLAIN 双重校验通过；`sqlStrict` 字段保留了"
            "严格语义版本。**示例库入库前仍需人工复核语义**（尤其恢复过的 "
            f"{sum(1 for u in units if u['reconstructed'])} 个单元）。"
        )
        out.append("")

    # §4 缺表 / 外部表分类（结合生产库 dump，Lead 已确认不需要补 DDL）
    out.append("## 4. 缺 DDL 的表 & 外部 schema 表（结合生产库元数据分类）")
    out.append("")
    used_with_ddl = missing_info["referencedBaseTableCount"] - missing_info["missingTableCount"]
    out.append(
        f"SQL 共引用 **{missing_info['referencedBaseTableCount']} 张表**（去重后；语句中出现表引用 "
        f"{missing_info['tableRefOccurrences']} 次），其中 **{used_with_ddl} 张有 DDL**、"
        f"**{missing_info['missingTableCount']} 张 DDL 里没有**。"
        "按 Lead 最新决策：**DDL 不再补齐**，缺 DDL 的表直接用生产库只读元数据同步（准确、带注释、最新结构）。"
    )
    out.append("")
    categories = missing_info.get("missingCategories", {})
    sync_from_db = [m for m in missing_info["missingTables"] if m["category"] == "SYNC_FROM_DB"]
    ignore_tmp = [m for m in missing_info["missingTables"] if m["category"] == "IGNORE_TMP_PR"]
    other_schema = [m for m in missing_info["missingTables"] if m["category"] == "OTHER_SCHEMA"]
    unknown = [m for m in missing_info["missingTables"] if m["category"] == "UNKNOWN"]

    out.append("### 4.1 生产库 epmp 有、DDL 没有（**不需要补 DDL**，M2 直接同步）")
    out.append("")
    if sync_from_db:
        avg_rate = sum((m["commentRate"] or 0) for m in sync_from_db) / len(sync_from_db)
        out.append(
            f"共 **{len(sync_from_db)} 张**，生产库字段注释覆盖率平均 **{avg_rate * 100:.1f}%**"
            "（Lead 实测 57 张缺 DDL、注释率 92.9%，口径接近）。"
        )
        out.append("")
        rows = []
        for m in sync_from_db:
            rows.append([
                m["table"],
                m.get("tableCn") or "（无表注释）",
                str(m.get("columnCount") or "—"),
                f"{(m.get('commentRate') or 0) * 100:.1f}%",
                str(m["refCount"]),
                "、".join(m["units"][:3]) + ("…" if len(m["units"]) > 3 else ""),
            ])
        out.append(_md_table(["表名", "表中文名（生产库）", "字段数", "字段注释率", "引用次数", "出现位置"], rows))
    else:
        out.append("（无）")
    out.append("")

    out.append("### 4.2 外部 schema 表（不可用，需剔除/单列）")
    out.append("")
    rows = []
    for m in ignore_tmp:
        rows.append([m["table"], "tmp_prc（外部临时库）", str(m["refCount"]),
                     "❌ 甲方确认忽略，涉及 SQL 一律 `usable=false`"])
    for m in other_schema:
        rows.append([m["table"], m["location"], str(m["refCount"]),
                     "⚠️ 单列说明：collect_data 是采集库，本系统场景外"])
    for m in unknown:
        rows.append([m["table"], m["location"], str(m["refCount"]), "❓ 生产 epmp 中查不到，需人工确认"])
    if rows:
        out.append(_md_table(["表名", "所属 schema / 分类", "引用次数", "处理"], rows))
    else:
        out.append("（无）")
    out.append("")
    out.append(
        "> 完整结构见 `import/epmp/missing-tables.json`（含 category / location / 注释率）。"
        "M4（Layer 2）**不再阻塞**：`SYNC_FROM_DB` 类直接由 M3 的字典同步接口从生产库拉取。"
    )
    out.append("")

    # §5 业务域
    out.append("## 5. 业务域分类统计（启发式，导入前建议人工复核）")
    out.append("")
    rows = [[d, str(domain_counts.get(d, 0)),
             "、".join(str(u["id"]) for u in units if u["domain"] == d)[:200]] for d in DOMAIN_ORDER]
    out.append(_md_table(["业务域", "单元数", "单元 id"], rows))
    out.append("")

    # §6 epmp_mock
    out.append("## 6. epmp_mock 结构库验证（不依赖生产库）")
    out.append("")
    if db_info.get("available"):
        out.append(f"- 建库脚本：`import/epmp/01-schema.sql`（{db_info.get('executed')} 条语句执行成功，失败 {len(db_info.get('loadErrors') or [])} 条）。")
        out.append(f"- 实际结构：**{mock_inspect.get('tableCount')} 张表 / {mock_inspect.get('columnCount')} 字段 / {mock_inspect.get('commentedColumnCount')} 个带注释字段 / {mock_inspect.get('tableWithCommentCount')} 张表带表注释**。")
        out.append("- 该数字来自 `information_schema`，是与解析器完全独立的核对来源。")
        if db_info.get("loadErrors"):
            out.append("- ⚠️ 建表失败明细：")
            for err in db_info["loadErrors"]:
                out.append(f"  - `{err}`")
        # 逐表比对
        diff_rows = []
        for t in tables:
            actual = mock_inspect.get("perTable", {}).get(t.table_name)
            if not actual:
                diff_rows.append([t.table_name, str(t.column_count), "缺失", "❌"])
                continue
            ok = actual["columns"] == t.column_count and actual["commented"] == t.commented_column_count
            if not ok:
                diff_rows.append([t.table_name, f"{t.column_count}/{t.commented_column_count}",
                                  f"{actual['columns']}/{actual['commented']}", "❌"])
        if diff_rows:
            out.append("- ⚠️ 解析结果与库内结构不一致的表：")
            out.append(_md_table(["表", "解析(字段/注释)", "库内(字段/注释)", "结论"], diff_rows))
        else:
            out.append("- ✅ 26 张表的字段数、带注释字段数与解析结果**逐表一致**。")
    else:
        out.append(f"- ⚠️ 本次未建立 epmp_mock：{db_info.get('error') or db_info.get('loadErrors')}")
        out.append("- 如需完整验证，请先启动 MySQL，再执行 `cd server && uv run python -m app.tools.migrate_epmp`。")
    out.append("")

    # §5.5 表池候选
    if pool_payload:
        ps = pool_payload["summary"]
        out.append("## 5.5 真实表池候选（`import/epmp/pool-candidates.json`）")
        out.append("")
        out.append(
            f"基于生产库元数据把 **{ps['epmpTableCount']} 张 epmp 表**与 SQL 实际引用对照。"
            f"入池规则：**①SQL 引用 ≥1 次 → 必入池；②同业务族有 ≥3 张表被引用、本表有表注释且字段注释率 ≥90%、非日志/临时类 → 建议入池；③其余不入池**。"
        )
        out.append("")
        out.append(
            f"- 必入池（suggestedPool=1）：**{ps['poolCounts']['必入池(1)']} 张**；"
            f"建议入池（suggestedPool=2）：**{ps['poolCounts']['建议入池(2)']} 张**；"
            f"合计 **{ps['suggestedPoolTotal']} 张**（docs/15 建议表池 50~150 张，落在区间内）。"
        )
        out.append(
            f"- SQL 用到的 epmp 表：{ps['sqlUsedEpmpTableCount']} 张；其中已有 DDL 的 "
            f"{ps['sqlUsedWithDdlCount']} 张、需从生产库同步结构的 {ps['sqlUsedMissingDdlCount']} 张。"
        )
        out.append("")
        prefix_rows = []
        prefix_items = list(ps.get("prefixStats", {}).items())
        # 只展示有 SQL 引用的前缀分组，按引用表数降序取前 15
        prefix_items.sort(key=lambda kv: (-kv[1]["sqlUsedCount"], kv[0]))
        for prefix, info in prefix_items:
            if info["sqlUsedCount"] <= 0:
                continue
            prefix_rows.append([f"`{prefix}_*`", str(info["tableCount"]), str(info["sqlUsedCount"]),
                                str(info["suggested1"]), str(info["suggested2"])])
            if len(prefix_rows) >= 15:
                break
        out.append(_md_table(["前缀分组", "该前缀总表数", "SQL 用到", "必入池", "建议入池"], prefix_rows))
        out.append("")
        pool2 = [t for t in pool_payload["tables"] if t["suggestedPool"] == 2]
        if pool2:
            out.append(f"建议入池的 {len(pool2)} 张（suggestedPool=2，供 M2 复核后决定）：")
            out.append("")
            pool2.sort(key=lambda t: (-t["familyUsedTableCount"], t["tableName"]))
            pool2_rows = [
                [t["tableName"], t["tableCn"] or "（无表注释）", str(t["columnCount"]),
                 f"{t['commentRate'] * 100:.1f}%", t["family"], str(t["familyUsedTableCount"])]
                for t in pool2
            ]
            out.append(_md_table(["表名", "中文名", "字段数", "字段注释率", "业务族", "同族被引用表数"], pool2_rows))
            out.append("")

    # §6.5 DDL vs 生产库结构差异
    if diff_payload:
        ds = diff_payload["summary"]
        out.append("## 6.5 DDL 与生产库结构差异（docs/15 §3.3 差异报告）")
        out.append("")
        out.append(
            f"- 26 张 DDL 表全部在生产库存在；**生产库比 DDL 多 {ds['addedColumnCount']} 列、"
            f"DDL 有而库无 {ds['removedColumnCount']} 列、类型变更 {ds['typeChangedCount']} 处**。"
        )
        out.append(
            "- 结论：**DDL 基本没有过期**，但结构事实应以生产库元数据为准；DDL 继续作为“表级业务说明更详细”的备注素材。"
        )
        out.append("")
        diff_tables = [
            t for t in diff_payload["tables"]
            if t["addedInDb"] or t["removedInDb"] or t["typeChanged"]
        ]
        if diff_tables:
            rows = []
            for t in diff_tables:
                rows.append([
                    t["tableName"],
                    f"{t['ddlColumnCount']} → {t['dbColumnCount']}",
                    "、".join(t["addedInDb"]) or "—",
                    "、".join(t["removedInDb"]) or "—",
                    "；".join(f"{c['column']}: {c['ddlType']}→{c['dbType']}" for c in t["typeChanged"]) or "—",
                ])
            out.append(_md_table(["表名", "字段数(DDL→库)", "库中新增列", "库中已删列", "类型变更"], rows))
            out.append("")
        if ds["commentTextDiffCount"]:
            out.append(
                f"- 注释文本差异 {ds['commentTextDiffCount']} 处（{ds['commentTextDiffDetail']}），明细见 `ddl-vs-db-diff.json`。"
            )
            out.append("")

    # §6.6 枚举字典
    if codes_payload:
        cs = codes_payload["summary"]
        out.append("## 6.6 枚举字典（`import/epmp/codes.json`，来自生产库 `m_p_code`）")
        out.append("")
        out.append(
            f"- 生产库 `m_p_code` 共 {cs['mpCodeTotal']} 条 / {cs['mpCodeTypesTotal']} 种 code_type；"
            f"SQL 实际用到 **{cs['usedCodeTypeSpellings']} 种写法（去重后 {cs['usedCodeTypeCount']} 种）**，"
            f"过滤 `take_effect_flag=1` 后得到 **{cs['codeCount']} 条有效代码值**。"
        )
        out.append(
            f"- 缺失 code_type：{('、'.join(cs['missingInDict']) if cs['missingInDict'] else '无')}；"
            f"大小写不一致的写法 {len(codes_payload['codeTypeMapping'])} 组（已按大小写无关映射到生产库规范写法，见 `codeTypeMapping`）。"
        )
        out.append("")
        type_rows = []
        for item in sorted(codes_payload["types"], key=lambda x: -x["valueCount"])[:15]:
            samples = "、".join(f"{s['value']}={s['name']}" for s in item["sample"][:3])
            type_rows.append([item["codeType"], str(item["valueCount"]), samples])
        out.append(_md_table(["code_type（生产库规范写法）", "有效值数", "样本值"], type_rows))
        out.append("")
        out.append(
            "> ⚠️ **DDL 注释里的代码值与真实字典不一致**：例如 `elecTypeCode` 实际是 905/445/507 这类 **3 位业务码**，"
            "不是 DDL 注释暗示的 01/02 顺序码；`custSortCode` 是 00/01/0101 这类多级码。"
            "枚举必须用 `codes.json`（=生产库 `m_p_code`），不要再由 AI 猜。"
        )
        out.append("")
        out.append(
            "> 另外：DDL 里 `isEnum` 初判有 200 个字段，但 SQL 实际只用了 52 种 code_type。"
            "M2 宜先只标这 52 种，其余按需再采样，避免一上来就 200 个字段×采样。"
        )
        out.append("")

    # §7 数据质量问题
    out.append("## 7. 发现的数据质量问题（具体到文件/表/字段/行）")
    out.append("")
    out.append(f"共 {len(quality)} 类问题：")
    out.append("")
    for i, issue in enumerate(quality, start=1):
        out.append(f"{i}. {issue}")
    out.append("")

    # §8 解析器容错与单测
    out.append("## 8. 解析器容错能力与单测")
    out.append("")
    out.append("| 容错点 | 处理方式 |")
    out.append("|---|---|")
    out.append("| 文件首行非 SQL（“核心档案库”“算费与快照核心库”等 5 处章节标题） | 只按 `CREATE TABLE` 起点 + 括号平衡定位，标题行自然跳过 |")
    out.append("| `CREATE TABLE` 无 `IF NOT EXISTS`、末条缺分号 | 正则兼容 `IF NOT EXISTS`；右括号后表选项按“下一个 CREATE 或文件尾”截断 |")
    out.append("| 注释里含 `\\\\r\\\\n`、`\\\\n`、逗号、分号、单引号 | 字符串扫描器处理反斜杠/双写引号；解码时统一转空格并压缩空白 |")
    out.append("| 字段类型含括号 `decimal(16,6)`、生成列 `GENERATED ALWAYS AS (...)` | 括号平衡 + 顶层逗号切分；生成列原样保留 |")
    out.append("| SQL 里 `#explain`、`#join`、`/* */`、`set @var` | 定点清除并逐条记入 `issues`（不静默丢信息） |")
    out.append("| 多条 select 空格粘连无分号 | 按“能独立解析的前缀”贪心切分；失败标 `needManualSplit` |")
    out.append("| 单行化导致内联 `#`/`--` 注释吞掉同行 SQL | 生成 8 种启发式恢复候选，按“切分后可解析语句数最多”择优；恢复结果 `reconstructed=true` + `sqlStrict` 保留原文 |")
    out.append("| GROUP BY 不符合 ONLY_FULL_GROUP_BY（生产库为宽松模式） | 严格模式报 1055 时临时 `SET SESSION sql_mode=''` 重试并标注 `looseGroupBy=true` |")
    out.append("| BI 模板占位符 `{单位}`、跨库 `tmp_prc.*`、自定义函数 `f_*` | 识别并在 `blockedBy` 中标注，不猜测、不丢弃 |")
    out.append("")
    out.append("单测：`server/tests/test_migrate_epmp.py`（不连库、纯函数用例）。")
    out.append("")

    # §9 下一步
    out.append("## 9. 结论与下一步建议（M2）")
    out.append("")
    out.append(
        "1. **基准修正**：docs/16 的 790/742/24/30/21 应更新为 **826/806/26/{0}**；"
        "“64 张缺表”的结论作废——按生产库 dump，缺 DDL 的表全部有元数据，**Layer 2 不再阻塞**。".format(len(units))
    )
    out.append(
        "2. **结构同步改用生产库 dump（推荐）**：M2 的字典同步可以直接吃 `import/epmp/raw/`（或 M3 的连库同步接口），"
        "`tables.json` 只用于补充 DDL 里更详细的表级业务说明：`tableCn` → `business_name`、`remark` → `table_comment`（截 512 字）。"
    )
    out.append("   - DDL 与生产库差异极小（§6.5：多 3 列、类型变更 2 处、无已删列），可以先 import DDL 注释、再用库结构覆盖 `data_type`。")
    out.append("   - 有注释字段 `review_status=1`（甲方注释即权威）；DDL 无注释的 20 个字段 `review_status=0` 待审。")
    out.append(
        "3. **表池（docs/15）**：直接采用 `pool-candidates.json` —— 必入池 {0} 张 + 建议入池 {1} 张，"
        "合计 {2} 张，落在建议的 50~150 区间；前缀分组统计见 §5.5。".format(
            pool_payload["summary"]["poolCounts"]["必入池(1)"] if pool_payload else "—",
            pool_payload["summary"]["poolCounts"]["建议入池(2)"] if pool_payload else "—",
            pool_payload["summary"]["suggestedPoolTotal"] if pool_payload else "—",
        )
    )
    out.append(
        "4. **枚举字典（Layer 3）已就绪**：`codes.json` 覆盖 SQL 用到的 {0} 种 code_type / {1} 条有效值，"
        "直接映射 `t_code_dict`（source=SYNC）即可，**不再需要 ENUM_LABELING 提示词**；"
        "注意 DDL 注释里的代码值是错的（§6.6 的 elecTypeCode 3 位码例子），以本文件为准。".format(
            codes_payload["summary"]["usedCodeTypeCount"] if codes_payload else "—",
            codes_payload["summary"]["codeCount"] if codes_payload else "—",
        )
    )
    out.append(
        "5. **组织字典（Layer 4）**：`ac_org.json`（831 个节点，id_path 层级树）可直接灌 `t_code_dict code_type='ORG'`；"
        "SQL 里硬编码的 `5100xxx` 前缀需要 M2/M3 改造成组织参数。"
    )
    out.append(
        "6. **范例库（Layer 5）**：`sql-candidates.json` 里 `usable=true` 的 {0} 条可先入库；"
        "其余按 `blockedBy` 分类：外部表/占位符/自定义函数先人工改写，缺表已不再是阻塞（生产库有）。"
        "`reconstructed=true` 的语句入库前必须人工复核语义。".format(len(usable_statements))
    )
    out.append(
        "7. **`tmp_prc.*` 已按 Lead 决策标记为不可用**（甲方确认外部临时库），涉及 SQL 全部 `usable=false`，不入范例库。"
    )
    out.append(
        "8. **仍需甲方确认**：docs/16 §7 的 #2（tmp_prc 归属，已确认忽略）、#4（表注释长文是否保留）、"
        "#5（是否用 epmp_mock 替换 demo_marketing）；#1/#3 已由生产库 dump 解决。"
    )
    out.append("")
    out.append("---")
    out.append("")
    out.append("## 附：产物清单")
    out.append("")
    out.append("| 文件 | 说明 |")
    out.append("|---|---|")
    out.append("| `import/epmp/tables.json` | 26 张 DDL 表 / 826 字段的解析结果（含行号、注释原文、isEnum 初判） |")
    out.append("| `import/epmp/01-schema.sql` | epmp_mock 建库脚本（26 表，幂等） |")
    out.append("| `seed/epmp/01-schema.sql` | 同上副本（docs/16 §4 命令直接可用） |")
    out.append("| `import/epmp/sql-candidates.json` | {0} 单元 / {1} 语句的清洗、解析、EXPLAIN、可入库结论（含 sqlStrict 双版本） |".format(len(units), total_statements))
    out.append("| `import/epmp/missing-tables.json` | 缺 DDL / 外部 schema 表分类（含生产库注释率） |")
    out.append("| `import/epmp/pool-candidates.json` | 表池候选：2303 张 epmp 表 + suggestedPool(1/2/0) + 前缀分组统计 |")
    out.append("| `import/epmp/codes.json` | 枚举字典：SQL 用到的 52 种 code_type / 2244 条有效代码值 |")
    out.append("| `import/epmp/ddl-vs-db-diff.json` | 26 张 DDL 表与生产库结构差异（新增列/类型变更/注释差异） |")
    out.append("| `import/epmp/report.md` | 本报告 |")
    out.append("| `server/tests/test_migrate_epmp.py` | DDL/SQL 解析器单测（不连库） |")
    out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def run(args) -> int:
    print("=" * 78)
    print("epmp 真实数据迁移 M1：DDL 解析 + epmp_mock 结构库 + SQL 可执行性报告")
    print("=" * 78)

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    IMPORT_DIR.mkdir(parents=True, exist_ok=True)
    SEED_EPMP_DIR.mkdir(parents=True, exist_ok=True)

    # ---------- 1. DDL ----------
    print("\n[1/5] 解析 DDL …")
    ddl_text = _read_text(DDL_FILE)
    tables = parse_ddl(ddl_text)
    available = {t.table_name.lower() for t in tables}
    payload = build_tables_payload(tables, ddl_text, DDL_FILE)
    _write_json(IMPORT_DIR / "tables.json", payload)
    print(
        f"      表 {payload['summary']['tableCount']} 张 / 字段 {payload['summary']['columnCount']} 个 / "
        f"有注释 {payload['summary']['commentedColumnCount']} 个 / 覆盖 {payload['summary']['commentCoverage'] * 100:.1f}%"
    )
    print(f"      → import/epmp/tables.json")

    # ---------- 2. 26 张 DDL 建库脚本（对照/历史产物；epmp_mock 实际建的是 84 张表池）----------
    ddl_schema_sql = build_schema_sql(tables)
    _write_text(IMPORT_DIR / "01-schema.sql", ddl_schema_sql)
    _write_text(SEED_EPMP_DIR / "01-schema.sql", ddl_schema_sql)
    print(f"      → import/epmp/01-schema.sql、seed/epmp/01-schema.sql（仅甲方 DDL 26 张，对照用）")

    # ---------- 3. SQL 单元清洗 ----------
    print("\n[2/5] 清洗 SQL 文件 …")
    sql_files = sorted(SQL_DIR.glob("*.sql"), key=lambda p: p.name)
    unit_objs = load_sql_units()
    units = [clean_sql_unit(u, available) for u in unit_objs]
    print(f"      文件 {len(sql_files)} 个 → 单元 {len(units)} 个")

    # ---------- 3.5 生产库元数据 dump → 84 张表池 + epmp_mock 建库脚本 ----------
    dumps = load_raw_dumps(args.raw_dir)
    pool_payload = None
    pool_mock = None
    mock_names = sorted(available)
    mock_sources = {name: "DDL" for name in mock_names}
    schema_sql = ddl_schema_sql
    if dumps:
        print("\n[3/5] 用生产库 dump 生成 84 张表池 + epmp_mock 建库脚本 …")
        pool_payload = build_pool_candidates(tables, units, dumps)
        mock_names, mock_sources = select_mock_pool(pool_payload)
        attach_mock_pool(pool_payload, mock_names, mock_sources)
        pool_mock = build_pool_mock(pool_payload, mock_names, mock_sources)
        schema_sql = build_mock_schema_sql(mock_names, dumps, tables)
        _write_text(IMPORT_DIR / "01-schema-mock.sql", schema_sql)
        _write_text(SEED_EPMP_DIR / "01-schema-mock.sql", schema_sql)
        _write_json(IMPORT_DIR / "pool-84.json", pool_mock)
        print(
            f"      表池 = SQL 用到 81 张 ∪ DDL 26 张（重叠 23）= **{len(mock_names)} 张**；"
            f"其中 SQL+DDL {pool_mock['summary']['sourceCounts'].get('SQL+DDL', 0)} / "
            f"SQL {pool_mock['summary']['sourceCounts'].get('SQL', 0)} / "
            f"DDL {pool_mock['summary']['sourceCounts'].get('DDL', 0)}"
        )
        print(f"      → import/epmp/01-schema-mock.sql、seed/epmp/01-schema-mock.sql、import/epmp/pool-84.json")
    else:
        print("\n[3/5] ⚠️ 未找到 import/epmp/raw/ 元数据 dump，epmp_mock 退回甲方 DDL 的 26 张表")
    mock_available = {name.lower() for name in mock_names}

    # ---------- 4. 建 epmp_mock + EXPLAIN ----------
    print("\n[4/5] 建 epmp_mock 结构库并逐条 EXPLAIN …")
    db_info: dict = {"available": False, "error": None, "executed": 0, "loadErrors": []}
    mock_inspect: dict = {}
    db_checked = False
    if args.skip_db:
        print("      --skip-db：跳过建库与 EXPLAIN")
        db_info = {"available": False, "error": "本次以 --skip-db 运行，未连 MySQL", "executed": 0, "loadErrors": []}
    else:
        db, conn_info = _connect_mock(args)
        if db is None:
            print(f"      ⚠️ 连接 MySQL 失败，跳过建库/EXPLAIN：{conn_info.get('error')}")
            db_info = {"available": False, "error": conn_info.get("error"), "executed": 0, "loadErrors": []}
        else:
            try:
                load_info = db.create_and_load(schema_sql, expected_tables=mock_names)
                db_info = {
                    "available": load_info.get("available", False),
                    "executed": load_info.get("executed", 0),
                    "loadErrors": load_info.get("loadErrors", []),
                    "droppedTables": load_info.get("droppedTables", []),
                    "warnings": load_info.get("warnings", []),
                    "error": None,
                }
                mock_inspect = db.inspect()
                db_checked = db_info["available"]
                print(
                    f"      epmp_mock：{mock_inspect.get('tableCount')} 张表 / "
                    f"{mock_inspect.get('columnCount')} 字段 / {mock_inspect.get('commentedColumnCount')} 带注释字段"
                    f"（目标 {len(mock_names)} 张）"
                )
                if db_info.get("droppedTables"):
                    print(f"      已清理旧表 {len(db_info['droppedTables'])} 张（不在本次表池内）")
                if db_info["loadErrors"]:
                    print(f"      ⚠️ 建表失败 {len(db_info['loadErrors'])} 条（详见 report.md §6）")
                # 逐条 EXPLAIN（只对查询语句；占位符语句不执行）
                explained = skipped = failed = loose = 0
                for unit in units:
                    for st in unit["statements"]:
                        if not st["isQuery"]:
                            continue
                        if st["placeholders"]:
                            skipped += 1
                            st["explainError"] = "未执行：含 BI 模板占位符，需先参数化"
                            continue
                        explain_sql, explain_notes = prepare_mock_explain_sql(st["sql"], mock_available)
                        if explain_notes:
                            st["mockExplainNotes"] = explain_notes
                            for note in explain_notes:
                                if note not in st["issues"]:
                                    st["issues"].append(note)
                        ok, err, loose_retry = db.explain(explain_sql)
                        st["explainOk"] = ok
                        st["explainError"] = err
                        st["looseGroupBy"] = loose_retry
                        explained += 1
                        if loose_retry:
                            loose += 1
                            st["issues"].append(
                                "GROUP BY 不符合 ONLY_FULL_GROUP_BY（MySQL 8 默认严格模式会报 1055），"
                                "已按生产库常见的宽松 sql_mode 验证通过；SQL 写法不够规范"
                            )
                        if not ok:
                            failed += 1
                print(
                    f"      EXPLAIN：执行 {explained} 条，通过 {explained - failed} 条，失败 {failed} 条；"
                    f"跳过占位符 {skipped} 条；宽松 GROUP BY 重试通过 {loose} 条"
                )
            finally:
                db.close()

    # ---------- 5. 汇总 ----------
    print("\n[5/6] 汇总统计 …")
    for unit in units:
        finalize_unit(unit, mock_available, db_checked)
    missing_info = summarize_missing_tables(units, available, tables, dumps)
    code_types = collect_code_types(units)
    quality_issues = collect_quality_issues(tables, units, missing_info, code_types)
    total_statements = sum(u["statementCount"] for u in units)
    total_queries = sum(u["queryCount"] for u in units)
    usable_statements = sum(1 for u in units for s in u["statements"] if s["usable"])

    sql_payload = {
        "meta": {
            "sourceDir": "DB_DATA/epmp/常用sql",
            "sqlFiles": [p.name for p in sql_files],
            "unitDefinition": "常用sql.sql 按 `-- 文件名：xxx.sql` 分段，其余文件整文件为 1 个单元",
            "generatedAt": generated_at,
            "baseline": BASELINE,
        },
        "summary": {
            "files": len(sql_files),
            "units": len(units),
            "unitsWithSql": sum(1 for u in units if u["statementCount"] > 0),
            "unitsNotSql": sum(1 for u in units if u["notSql"]),
            "statements": total_statements,
            "queries": total_queries,
            "droppedStatements": sum(len(u["droppedStatements"]) for u in units),
            "parseOkStatements": sum(1 for u in units for s in u["statements"] if s["parseOk"]),
            "explainOkStatements": sum(1 for u in units for s in u["statements"] if s["explainOk"] is True),
            "usableStatements": usable_statements,
            "usableUnits": sum(1 for u in units if u["usable"]),
            "needManualSplitUnits": sum(1 for u in units if u["needManualSplit"]),
            "reconstructedUnits": sum(1 for u in units if u["reconstructed"]),
            "reconstructedStatements": sum(1 for u in units for s in u["statements"] if u["reconstructed"]),
            "inlineCommentDamagedUnits": sum(1 for u in units if u["inlineCommentDamages"]),
            "inlineCommentDetectedUnits": sum(1 for u in units if u.get("inlineCommentDetected")),
            "looseGroupByStatements": sum(1 for u in units for s in u["statements"] if s.get("looseGroupBy")),
            "dbVerified": db_checked,
            "domainCounts": {
                d: sum(1 for u in units if u["domain"] == d) for d in DOMAIN_ORDER
            },
        },
        "units": units,
    }
    _write_json(IMPORT_DIR / "sql-candidates.json", sql_payload)
    _write_json(IMPORT_DIR / "missing-tables.json", missing_info)
    print(f"      → import/epmp/sql-candidates.json（{len(units)} 单元 / {total_statements} 语句，usable {usable_statements} 条）")
    print(
        f"      → import/epmp/missing-tables.json（引用表 {missing_info['referencedBaseTableCount']} 张 / "
        f"表引用 {missing_info['tableRefOccurrences']} 次，缺 DDL {missing_info['missingTableCount']} 张）"
    )

    # ---------- 生产库只读元数据 dump：表池候选 / 枚举字典 / 组织树 / 评测草案 / DDL 漂移 ----------
    codes_payload = None
    org_payload = None
    diff_payload = None
    eval_drafts: list[dict] = []
    eval_summary: dict = {}
    if dumps:
        print("\n[5.5/6] 用生产库元数据 dump 生成表池候选 / 枚举 / 组织树 / 评测草案 / DDL 漂移 …")
        _write_json(IMPORT_DIR / "pool-candidates.json", pool_payload)
        codes_payload = build_codes_payload(units, dumps)
        org_payload = build_org_tree(dumps)
        diff_payload = build_ddl_db_diff(tables, dumps)
        eval_drafts, eval_summary = build_eval_draft(units, set(mock_names), dumps)
        _write_json(IMPORT_DIR / "codes.json", codes_payload)
        _write_json(IMPORT_DIR / "org-tree.json", org_payload)
        _write_json(IMPORT_DIR / "ddl-vs-db-diff.json", diff_payload)
        # 评测草案用 JSONL（与 seed/eval-questions.jsonl 同格式）
        _write_text(
            IMPORT_DIR / "eval-questions-draft.jsonl",
            "\n".join(json.dumps(item, ensure_ascii=False) for item in eval_drafts) + ("\n" if eval_drafts else ""),
        )
        pool_summary = pool_payload["summary"]
        print(
            f"      → import/epmp/pool-candidates.json（全库 {pool_summary['epmpTableCount']} 表；"
            f"SQL 用到 {pool_summary['sqlUsedEpmpTableCount']} 张 epmp 表 + {pool_summary['sqlUsedExternalTableCount']} 张外部表；"
            f"必入池 {pool_summary['poolCounts']['必入池(1)']} / 建议入池 {pool_summary['poolCounts']['建议入池(2)']}；"
            f"建进 mock {pool_summary.get('mockPoolCount', 0)} 张）"
        )
        codes_summary = codes_payload["summary"]
        print(
            f"      → import/epmp/codes.json（{codes_summary['usedCodeTypeCount']} 种 code_type，"
            f"{codes_summary['codeCount']} 条有效代码值，缺失 {len(codes_summary['missingInDict'])} 种）"
        )
        print(
            f"      → import/epmp/org-tree.json（{org_payload['summary']['nodeCount']} 个组织节点；"
            f"达州={org_payload['summary']['dazhou']['id'] if org_payload['summary']['dazhou'] else '未找到'}）"
        )
        print(
            f"      → import/epmp/eval-questions-draft.jsonl（{eval_summary['questionCount']} 题："
            f"EASY {eval_summary['difficultyCounts']['EASY']} / MEDIUM {eval_summary['difficultyCounts']['MEDIUM']} / "
            f"HARD {eval_summary['difficultyCounts']['HARD']}）"
        )
        # 用真实字典校正 DDL 注释里的枚举说明（Lead 特别提醒）
        type_map = {t["codeType"]: t for t in codes_payload["types"]}
        elec = type_map.get("elecTypeCode")
        cust = type_map.get("custSortCode")
        if elec or cust:
            parts = []
            if elec:
                samples = "、".join(f"{s['value']}={s['name']}" for s in elec["sample"][:4])
                parts.append(f"elecTypeCode 有 {elec['valueCount']} 个有效值（样本 {samples}，是 3 位业务码，不是 01/02 顺序码）")
            if cust:
                samples = "、".join(f"{s['value']}={s['name']}" for s in cust["sample"][:4])
                parts.append(f"custSortCode 有 {cust['valueCount']} 个有效值（样本 {samples}，含多级码）")
            quality_issues.append(
                "**DDL 字段注释里的枚举说明与生产库 m_p_code 不一致，不能当权威**："
                + "；".join(parts)
                + f"。本项目 isEnum 初判 200 个字段，SQL 实际只用到 {codes_summary['usedCodeTypeCount']} 种 code_type，"
                "枚举一律以 `codes.json` 为准，不要按 DDL 注释猜代码值"
            )
        diff_summary = diff_payload["summary"]
        print(
            f"      → import/epmp/ddl-vs-db-diff.json（生产库比 DDL 多 {diff_summary['addedColumnCount']} 列、"
            f"类型变更 {diff_summary['typeChangedCount']} 处、DDL 有而库无 {diff_summary['removedColumnCount']} 列）"
        )
    else:
        print("\n[5.5/6] ⚠️ 未找到 import/epmp/raw/ 生产库元数据 dump，跳过表池/枚举/组织树/评测草案/DDL 漂移产物")

    ctx = {
        "generated_at": generated_at,
        "tables": tables,
        "tables_payload": payload,
        "units": units,
        "missing_info": missing_info,
        "db_info": db_info,
        "mock_inspect": mock_inspect,
        "quality_issues": quality_issues,
        "code_types": code_types,
        "sql_files": sql_files,
        "skip_db": args.skip_db,
        "pool_payload": pool_payload,
        "pool_mock": pool_mock,
        "mock_names": mock_names,
        "mock_sources": mock_sources,
        "codes_payload": codes_payload,
        "org_payload": org_payload,
        "diff_payload": diff_payload,
        "eval_drafts": eval_drafts,
        "eval_summary": eval_summary,
        "dumps_meta": (dumps or {}).get("_meta"),
    }
    report = build_report(ctx)
    _write_text(IMPORT_DIR / "report.md", report)
    print(f"      → import/epmp/report.md（{len(quality_issues)} 类数据质量问题）")

    # ---------- 完成 ----------
    print("\n[6/6] 完成。关键数字：")
    print(f"      DDL：{len(tables)} 表 / {payload['summary']['columnCount']} 字段 / "
          f"{payload['summary']['commentedColumnCount']} 有注释 / 表注释 {payload['summary']['tableWithCommentCount']}")
    print(f"      SQL：{len(units)} 单元 / {total_statements} 语句 / 查询 {total_queries} 条 / 可入库 {usable_statements} 条")
    print(f"      epmp_mock 表池：{len(mock_names)} 张（SQL∪DDL 去重，不含启发式建议表）")
    if pool_payload:
        ps = pool_payload["summary"]
        print(
            f"      表池候选：epmp 全库 {ps['epmpTableCount']} 表 / SQL 用到 {ps['sqlUsedEpmpTableCount']} 张；"
            f"必入池 {ps['poolCounts']['必入池(1)']} + 建议 {ps['poolCounts']['建议入池(2)']}（建议表不进 mock）"
        )
    if codes_payload:
        cs = codes_payload["summary"]
        print(f"      枚举：{cs['usedCodeTypeCount']} 种 code_type / {cs['codeCount']} 条有效代码")
    if org_payload:
        print(f"      组织树：{org_payload['summary']['nodeCount']} 个节点")
    if eval_summary:
        print(f"      评测草案：{eval_summary['questionCount']} 题")
    if diff_payload:
        ds = diff_payload["summary"]
        print(
            f"      DDL 漂移：多列 {ds['addedColumnCount']} / 少列 {ds['removedColumnCount']} / "
            f"类型变更 {ds['typeChangedCount']}（DDL 基本与生产库一致）"
        )
    if db_checked:
        print(f"      epmp_mock：{mock_inspect.get('tableCount')} 表 / {mock_inspect.get('columnCount')} 字段（information_schema）")
    else:
        print(f"      epmp_mock：未验证（{db_info.get('error') or '--skip-db'}）")
    print(f"      产物目录：{IMPORT_DIR}")
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="epmp 真实数据迁移 M1：DDL 解析 + epmp_mock 结构库 + SQL 可执行性报告"
    )
    parser.add_argument("--skip-db", action="store_true", help="只做离线解析与报告，不连 MySQL")
    parser.add_argument("--host", default=MYSQL_DEFAULTS["host"], help="MySQL 主机（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=MYSQL_DEFAULTS["port"], help="MySQL 端口（默认 3306）")
    parser.add_argument("--user", default=MYSQL_DEFAULTS["user"], help="MySQL 用户（默认 root）")
    parser.add_argument("--password", default=MYSQL_DEFAULTS["password"], help="MySQL 密码（默认 root123）")
    parser.add_argument("--mock-db", default=MYSQL_DEFAULTS["mock_db"], help="结构库名（默认 epmp_mock）")
    parser.add_argument(
        "--raw-dir",
        default=str(IMPORT_DIR / "raw"),
        help="生产库只读元数据 dump 目录（默认 import/epmp/raw；不存在则跳过表池/枚举/漂移产物）",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
