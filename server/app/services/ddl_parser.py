"""单表 DDL 解析（纯函数，M19）。

只支持单条 CREATE TABLE：解析出表名、表注释、字段（类型/可空/注释/中文名），
并生成「解析后重建 SQL」供本地结构库执行（不直接执行用户原文）。

安全：调用前会校验
- 去注释后只允许单条 CREATE TABLE
- 出现 DROP/ALTER/INSERT/UPDATE/DELETE/TRUNCATE/GRANT 等关键字 → BizError
- 多语句 → BizError
"""

import re
from dataclasses import dataclass, field

from app.core.errors import BizError

# 列定义里，数据类型后面可能出现的属性关键字（用于切出类型）
_COLUMN_ATTRIBUTE = re.compile(
    r"(?is)\b("
    r"NOT\s+NULL|NULL\b|DEFAULT\b|COMMENT\b|COLLATE\b|CHARACTER\s+SET\b|"
    r"AUTO_INCREMENT\b|ON\s+UPDATE\b|GENERATED\b|REFERENCES\b|"
    r"PRIMARY\s+KEY\b|UNIQUE\b|CHECK\b"
    r")"
)

_SKIP_ITEM = re.compile(
    r"(?is)^\s*("
    r"PRIMARY\s+KEY|UNIQUE(?:\s+KEY|\s+INDEX)?|KEY\b|INDEX\b|CONSTRAINT\b|"
    r"FOREIGN\s+KEY|CHECK\b|FULLTEXT(?:\s+KEY|\s+INDEX)?|SPATIAL(?:\s+KEY|\s+INDEX)?"
    r")"
)

_DANGEROUS = (
    "DROP", "ALTER", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "GRANT",
    "REVOKE", "RENAME", "REPLACE", "CALL", "EXECUTE", "OUTFILE", "DUMPFILE",
)

_COMMENT_OPTION = re.compile(r"(?is)\bCOMMENT\s*=\s*'((?:\\.|''|[^'])*)'")
_COLUMN_COMMENT = re.compile(r"(?is)\bCOMMENT\s+(?:=\s*)?'((?:\\.|''|[^'])*)'")
_REFERENCES_CLAUSE = re.compile(r"(?is)\s+REFERENCES\s+.+$")


@dataclass
class DdlColumn:
    """解析出的字段。"""

    name: str
    data_type: str
    nullable: bool
    comment: str
    business_name: str | None
    ordinal: int
    definition: str = field(default="", repr=False)


@dataclass
class ParsedDdl:
    table_name: str
    table_comment: str
    columns: list[DdlColumn]
    rebuilt_sql: str
    warnings: list[str] = field(default_factory=list)


def first_sentence(comment: str | None, max_len: int = 40) -> str | None:
    """注释首句：在 : ： ) ） ( （ 换行 ； ; 处截断，≤40 字。"""
    text = (comment or "").strip()
    if not text:
        return None
    positions = [text.find(ch) for ch in (":", "：", ")", "）", "(", "（", "\n", "；", ";")]
    positions = [pos for pos in positions if pos >= 0]
    if positions:
        text = text[: min(positions)].strip()
    if len(text) > max_len:
        text = text[:max_len].strip()
    return text or None


def _strip_comments(sql: str) -> str:
    """去掉 -- / # / /* */ 注释，但保留字符串与反引号标识符里内容。"""
    out: list[str] = []
    i = 0
    n = len(sql)
    quote: str | None = None
    while i < n:
        ch = sql[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(sql[i + 1])
                i += 2
                continue
            if ch == quote:
                if i + 1 < n and sql[i + 1] == quote:
                    out.append(sql[i + 1])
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
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            newline = sql.find("\n", i)
            i = n if newline == -1 else newline
            continue
        if ch == "#":
            newline = sql.find("\n", i)
            i = n if newline == -1 else newline
            continue
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            end = sql.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _strip_strings(sql: str) -> str:
    """把字符串字面量替换成 ''（用于安全检查，避免注释里的词误报）。"""
    out: list[str] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch in ("'", '"'):
            quote = ch
            i += 1
            while i < n:
                if sql[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if sql[i] == quote:
                    if i + 1 < n and sql[i + 1] == quote:
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append("''")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _split_top_level(body: str) -> list[str]:
    """按顶层逗号切分字段定义（忽略括号/引号里的逗号）。"""
    parts: list[str] = []
    start = 0
    depth = 0
    quote: str | None = None
    i = 0
    while i < len(body):
        ch = body[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                if i + 1 < len(body) and body[i + 1] == quote:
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
            depth = max(depth - 1, 0)
        elif ch == "," and depth == 0:
            parts.append(body[start:i])
            start = i + 1
        i += 1
    parts.append(body[start:])
    return [part.strip() for part in parts if part.strip()]


def _matching_paren(text: str, open_index: int) -> int:
    depth = 0
    quote: str | None = None
    i = open_index
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                if i + 1 < len(text) and text[i + 1] == quote:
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
    return -1


def _read_identifier(text: str, index: int) -> tuple[str, int]:
    i = index
    while i < len(text) and text[i].isspace():
        i += 1
    if i >= len(text):
        return "", i
    if text[i] == "`":
        i += 1
        value = []
        while i < len(text):
            if text[i] == "`":
                if i + 1 < len(text) and text[i + 1] == "`":
                    value.append("`")
                    i += 2
                    continue
                i += 1
                break
            value.append(text[i])
            i += 1
        return "".join(value), i
    match = re.match(r"[A-Za-z0-9_$]+", text[i:])
    if not match:
        return "", i
    return match.group(0), i + len(match.group(0))


def _decode_string(raw: str) -> str:
    return (
        raw.replace("''", "'")
        .replace("\\'", "'")
        .replace('\\"', '"')
        .replace("\\\\", "\\")
    )


def _quote_ident(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def validate_create_table(ddl: str) -> str:
    """安全检查：单条 CREATE TABLE；返回去注释后的文本。"""
    if not (ddl or "").strip():
        raise BizError("DDL 不能为空")
    cleaned = _strip_comments(ddl)
    no_strings = _strip_strings(cleaned)
    if not no_strings.strip():
        raise BizError("DDL 不能为空")
    stripped = no_strings.strip()
    if stripped.endswith(";"):
        stripped = stripped[:-1].rstrip()
    if ";" in stripped:
        raise BizError("只允许单条 CREATE TABLE 语句，禁止多语句")
    if not re.match(r"(?is)^\s*create\s+table\b", stripped):
        raise BizError("只允许 CREATE TABLE 语句（不支持 DROP/ALTER/INSERT 等）")
    if len(re.findall(r"(?is)\bcreate\s+table\b", stripped)) > 1:
        raise BizError("只允许单条 CREATE TABLE 语句，禁止多语句")
    upper = stripped.upper()
    for keyword in _DANGEROUS:
        if re.search(r"\b" + keyword + r"\b", upper):
            raise BizError(f"DDL 中包含不允许的关键字：{keyword}（只允许单条 CREATE TABLE）")
    return cleaned


def _parse_column(segment: str, ordinal: int) -> DdlColumn | None:
    name, pos = _read_identifier(segment, 0)
    if not name:
        return None
    rest = segment[pos:].strip()
    attr = _COLUMN_ATTRIBUTE.search(rest)
    data_type = (rest[: attr.start()] if attr else rest).strip()
    data_type = re.sub(r"\s+", " ", data_type)
    if not data_type:
        raise BizError(f"字段 {name} 缺少数据类型")
    nullable = not re.search(r"(?is)\bNOT\s+NULL\b", rest)
    comment = ""
    comment_match = _COLUMN_COMMENT.search(rest)
    if comment_match:
        comment = _decode_string(comment_match.group(1)).strip()
    definition_rest = _REFERENCES_CLAUSE.sub("", rest).strip()
    definition = f"{_quote_ident(name)} {definition_rest}".strip()
    return DdlColumn(
        name=name,
        data_type=data_type,
        nullable=nullable,
        comment=comment,
        business_name=first_sentence(comment),
        ordinal=ordinal,
        definition=definition,
    )


def parse_create_table(ddl: str) -> ParsedDdl:
    """解析单表 CREATE TABLE 并生成重建 SQL。"""
    cleaned = validate_create_table(ddl)
    prefix = re.match(
        r"(?is)^\s*create\s+table\s+(?:if\s+not\s+exists\s+)?", cleaned
    )
    assert prefix is not None
    name, pos = _read_identifier(cleaned, prefix.end())
    if not name:
        raise BizError("解析失败：缺少表名")
    # 允许 `库`.`表`
    i = pos
    while i < len(cleaned) and cleaned[i].isspace():
        i += 1
    if i < len(cleaned) and cleaned[i] == ".":
        name, pos = _read_identifier(cleaned, i + 1)
        if not name:
            raise BizError("解析失败：缺少表名")
    table_name = name

    open_index = cleaned.find("(", pos)
    if open_index < 0:
        raise BizError("解析失败：缺少字段定义括号（...）")
    close_index = _matching_paren(cleaned, open_index)
    if close_index < 0:
        raise BizError("解析失败：字段定义括号不匹配")
    body = cleaned[open_index + 1 : close_index]
    options = cleaned[close_index + 1 :]

    table_comment = ""
    option_match = _COMMENT_OPTION.search(options)
    if option_match:
        table_comment = _decode_string(option_match.group(1)).strip()

    columns: list[DdlColumn] = []
    primary_key_defs: list[str] = []
    for segment in _split_top_level(body):
        if _SKIP_ITEM.match(segment):
            if re.match(r"(?is)^\s*PRIMARY\s+KEY\b", segment):
                primary_key_defs.append(segment.strip())
            continue
        column = _parse_column(segment, len(columns) + 1)
        if column is not None:
            columns.append(column)
    if not columns:
        raise BizError("解析失败：没有解析到字段定义")

    definitions = [column.definition for column in columns] + primary_key_defs
    auto_column = next(
        (column for column in columns if re.search(r"(?is)\bAUTO_INCREMENT\b", column.definition)),
        None,
    )
    if auto_column and not primary_key_defs and not any(
        re.search(r"(?is)\bPRIMARY\s+KEY\b", definition) for definition in definitions
    ):
        definitions.append(f"PRIMARY KEY ({_quote_ident(auto_column.name)})")
        warnings = ["原 DDL 的 AUTO_INCREMENT 字段缺少主键，已自动补 PRIMARY KEY"]
    else:
        warnings = []

    comment_sql = f" COMMENT='{table_comment.replace(chr(39), chr(39) * 2)}'" if table_comment else ""
    rebuilt = (
        f"CREATE TABLE IF NOT EXISTS {_quote_ident(table_name)} (\n  "
        + ",\n  ".join(definitions)
        + "\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        + comment_sql
    )
    return ParsedDdl(
        table_name=table_name,
        table_comment=table_comment,
        columns=columns,
        rebuilt_sql=rebuilt,
        warnings=warnings,
    )


def public_columns(parsed: ParsedDdl) -> list[dict]:
    """预览接口用的字段列表（小驼峰）。"""
    return [
        {
            "name": column.name,
            "type": column.data_type,
            "nullable": column.nullable,
            "comment": column.comment,
            "businessName": column.business_name,
        }
        for column in parsed.columns
    ]
