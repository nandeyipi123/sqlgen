"""Schema 知识库：按数据源（知识库）加载到内存，拼成给大模型看的文本。

多知识库（M7 / docs/17 ADR-004）：
- 每个 ds_id 一份快照：表/字段/枚举/代码字典/白名单
- 只有 pool_status=1 的核心表参与 prompt 注入与字段白名单
- 枚举优先级：字段名以 `_code` 结尾 → 先查 t_code_dict（权威代码表）→ 查不到再退 t_column_enum
- 会话绑定 ds_id，不同库之间物理隔离（同名表不会互相污染）

数据来源（平台库）：
- t_table_dict / t_column_dict / t_column_enum / t_code_dict / t_datasource
"""

import logging
import re
import threading
from dataclasses import dataclass, field

from sqlalchemy import select

from app.core.config import settings
from app.core.db import PlatformSession
from app.models import CodeDict, ColumnDict, ColumnEnum, Datasource, Glossary, OrgDict, TableDict
from app.services.enum_mapping import code_type_candidates, resolve_column_codes
from app.services.schema_utils import (
    bare_table_name,
    is_multi_schema,
    parse_required_filter_cols,
    resolve_table_name,
    split_table_name,
)
from app.services.text_utils import bigrams, estimate_tokens, keyword_overlap

logger = logging.getLogger(__name__)

# 允许注入 prompt 的审核状态：1=通过、3=人工覆盖
REVIEWED_STATUSES = (1, 3)

# schema 文本的 token 预算（docs/02 §4.1）
# 小库 12000；大库（核心表 > 40）放宽到 16000，避免召回/组织段把表结构挤掉
MAX_SCHEMA_TOKENS = 12000
LARGE_SCHEMA_TOKENS = 16000
LARGE_DB_TABLE_THRESHOLD = 40


def schema_token_budget(core_table_count: int) -> int:
    """按核心表数量返回 schema 注入预算（大库更宽）。"""
    return LARGE_SCHEMA_TOKENS if core_table_count > LARGE_DB_TABLE_THRESHOLD else MAX_SCHEMA_TOKENS

# 表数超过这个值才做召回，否则全量注入
FULL_INJECT_TABLE_LIMIT = 40

# 召回时取前几张表
RECALL_TOP_N = 8

# 只有该状态（核心表）才参与注入与白名单
POOL_CORE = 1

# ---------- O4：高频基础字典表精简常驻注入（仅在核心池存在时生效） ----------
PINNED_DICT_TABLES: dict[str, set[str]] = {
    "ac_org": {"id", "name", "code", "short_name", "pid", "level", "id_path", "name_path", "type"},
    "m_p_code": {"code_type", "value", "name", "p_code"},
}
PINNED_CONS_TABLE = "m_c_cons"
PINNED_CONS_CORE_COLUMNS: set[str] = {
    "id", "cons_no", "cons_name", "cust_id", "org_no", "mr_sect_no",
    "status_code", "elec_type_code", "volt_code", "cons_sort_code",
    "ctl_mode", "elec_addr", "contract_cap", "run_cap", "build_date",
}
# 问题出现这些词且 m_c_cons 未被案例/召回选中时，保底注入核心列
PINNED_CONS_KEYWORDS = ("用户", "客户", "户号", "户名", "用电", "欠费", "电费", "电量")

# O6：缺失列反查命中表时自动补的关键标识/外键列
KEY_COLUMNS: tuple[str, ...] = (
    "id", "cons_id", "cons_no", "org_no", "cust_id", "sp_id", "mp_id", "meter_id",
    "tg_id", "line_id", "mr_sect_no", "calc_id", "prc_code", "para_vn", "ym", "rcvbl_ym",
)

# ---------- O1：超大枚举按需裁剪 ----------
# 每次最多展示的命中项
_ENUM_HIT_LIMIT = 15
# 高频核心枚举：允许保留全部命中项；无命中时展示大类码
_ENUM_FULL_HIT_WHITELIST = {"electypecode"}
_ENUM_MAJOR_VALUES = {"100", "200", "300", "400", "500", "800", "900"}


def _enum_label_core(label: str) -> str:
    """枚举中文名去掉前缀编号/空格后用于问题匹配。"""
    text = re.sub(r"^[\s0-9.\-_、]+", "", label or "").strip()
    return re.sub(r"\s+", "", text)


def _value_in_question(value: str, question: str) -> bool:
    """枚举值按边界匹配问题（避免 `1` 命中 `5100102` 这种误伤）。"""
    if not value or not question:
        return False
    pattern = r"(?<![0-9A-Za-z])" + re.escape(value) + r"(?![0-9A-Za-z])"
    return re.search(pattern, question) is not None


def _enum_hits(
    pairs: tuple[tuple[str, str], ...], question: str
) -> list[tuple[str, str]]:
    """从枚举 pairs 里挑出问题命中的项（值边界命中，或中文名包含/2-gram 重合）。"""
    if not question or not question.strip():
        return []
    hits: list[tuple[str, str]] = []
    for value, label in pairs:
        core = _enum_label_core(label)
        if _value_in_question(value, question):
            hits.append((value, label))
            continue
        if len(core) >= 2 and (
            core in question or bool(bigrams(core) & bigrams(question))
        ):
            hits.append((value, label))
    return hits


def _major_enum_pairs(pairs: tuple[tuple[str, str], ...]) -> list[tuple[str, str]]:
    """elecTypeCode 无命中时的大类码（整百码 100/200/...）。"""
    major = [pair for pair in pairs if pair[0] in _ENUM_MAJOR_VALUES]
    if major:
        return major
    return [
        pair
        for pair in pairs
        if pair[0].isdigit() and int(pair[0]) % 100 == 0 and int(pair[0]) > 0
    ][:10]

# 代码型字段后缀（用于推断 t_code_dict.code_type）
_CODE_SUFFIX = "_code"

# 组织名匹配时的通用词（避免"电力/供电"这种词把全树都召回）
# 注意：「电所」也要挡掉——否则问"北坝供电所"时，所有叫"XX供电所"的单位都会因 2 字窗口
# 命中「电所」而被召回，40 行组织段配额瞬间被同类供电所占满。
_ORG_GENERIC_WORDS = {
    "电力", "供电", "电所", "公司", "集团", "有限", "责任", "中心", "所", "站", "厂",
    "供电所", "分公司", "子公司", "省", "市", "县", "区",
}

# 一次最多注入多少个组织节点（token 预算）
MAX_ORG_NODES = 40


@dataclass
class ColumnSchema:
    """一个字段的知识（含统一的字段→代码类型解析结果）。"""

    column_name: str
    business_name: str | None
    data_type: str | None
    column_comment: str | None
    # 统一的解析结果（enum_mapping.resolve_column_codes）
    code_type: str | None = None
    code_type_source: str | None = None
    value_source: str | None = None  # CODE_DICT / COLUMN_ENUM / None
    resolved_by: str | None = None  # COLUMN_FIELD / INFERRED / COLUMN_ENUM / None
    pairs: list[tuple[str, str]] = field(default_factory=list)
    hint: str | None = None
    # 兼容旧字段
    code_enums: list[tuple[str, str]] = field(default_factory=list)
    field_enums: list[tuple[str, str]] = field(default_factory=list)

    @property
    def enums(self) -> list[tuple[str, str]]:
        """统一解析后的枚举值（映射不到则为空，不瞎猜）。"""
        return self.pairs


@dataclass
class TableSchema:
    """一张表的知识。"""

    ds_id: int
    table_name: str
    business_name: str | None
    table_comment: str | None
    is_common: int
    pool_status: int
    columns: list[ColumnSchema] = field(default_factory=list)
    schema_name: str = ""
    required_filter_cols: list[str] = field(default_factory=list)


@dataclass
class OrgSchema:
    """一个组织单位（t_org_dict）：单位名称 → org_no。"""

    org_no: str
    org_name: str
    short_name: str | None
    level: int | None
    parent_no: str | None
    id_path: str | None
    name_path: str | None


@dataclass
class KbSnapshot:
    """一个知识库（数据源）的内存快照。"""

    ds_id: int
    name: str
    display_name: str
    db_schema: str
    enabled: bool
    is_default: bool
    sort_no: int
    tables: list[TableSchema] = field(default_factory=list)
    # 只有核心表进白名单：{表名: set(字段名)}
    whitelist: dict[str, set[str]] = field(default_factory=dict)
    # 代码字典：{code_type(小写): {code_value: code_name}}
    code_dict: dict[str, dict[str, str]] = field(default_factory=dict)
    # 表名小写 -> 字典顺序（渲染稳定性）
    table_order: dict[str, int] = field(default_factory=dict)
    # 组织树（单位名 → org_no）；demo 库没有则为空，自动降级不注入
    orgs: list[OrgSchema] = field(default_factory=list)
    # 单位名 2~4 字片段 -> 出现在多少个单位名里（用于排除"坝供/电所"这类共性片段）
    org_window_freq: dict[str, int] = field(default_factory=dict)
    # 多 Schema 支持：默认 Schema（取自 Datasource.db_schema）及是否多 Schema 知识库
    default_schema: str = ""
    is_multi_schema: bool = False

    def __post_init__(self) -> None:
        if not self.default_schema and self.db_schema:
            self.default_schema = self.db_schema
        if not self.is_multi_schema:
            self.is_multi_schema = is_multi_schema(
                table.table_name for table in self.tables
            ) or any(bool(table.schema_name) for table in self.tables)


# 兼容别名
SchemaSnapshot = KbSnapshot


def _camel(text: str) -> str:
    """elec_type -> elecType；elecType -> elecType。"""
    parts = [part for part in re.split(r"[_\s]+", text) if part]
    if not parts:
        return text
    return parts[0] + "".join(part[:1].upper() + part[1:] for part in parts[1:])


def _parent_no(org: OrgSchema) -> str | None:
    """上级 org_no：优先用导入的 parent_no；缺失时从 id_path 末段推导。"""
    if org.parent_no:
        return org.parent_no
    if org.id_path:
        parts = [part for part in org.id_path.strip("/").split("/") if part]
        if len(parts) >= 2:
            return parts[-2]
    return None


def _org_window_freq(orgs: list[OrgSchema]) -> dict[str, int]:
    """统计单位名 2~4 字片段在多少个单位名里出现（同一单位只算一次）。

    用来识别"坝供""电所""供电"这类共性片段：它们出现在多个单位名里，不能当单位特征，
    否则问"北坝供电所"会把所有"XX坝供电所"一起召回。
    """
    freq: dict[str, int] = {}
    for org in orgs:
        windows: set[str] = set()
        for name in (org.org_name, org.short_name):
            if not name:
                continue
            max_window = min(4, len(name))
            for size in range(2, max_window + 1):
                for start in range(0, len(name) - size + 1):
                    windows.add(name[start : start + size])
        for window in windows:
            if window in _ORG_GENERIC_WORDS:
                continue
            freq[window] = freq.get(window, 0) + 1
    return freq


def _org_name_hit(
    org_name: str,
    short_name: str | None,
    question: str,
    ambiguous_windows: set[str] | None = None,
) -> bool:
    """问题文本里是否出现了单位名称（全名，或 2~4 字片段）。

    ambiguous_windows：在多个单位名里都出现过的片段（如"坝供"会命中所有"XX坝供电所"、
    "电所"会命中所有"XX供电所"）。这类片段不能当单位特征，否则问一个供电所会把
    同类供电所全召回来，40 行配额被占满。
    """
    skip = ambiguous_windows or set()
    for name in (org_name, short_name):
        if not name:
            continue
        if name in question:
            return True
        max_window = min(4, len(name))
        for size in range(2, max_window + 1):
            for start in range(0, len(name) - size + 1):
                window = name[start : start + size]
                if window in _ORG_GENERIC_WORDS or window in skip:
                    continue
                if window in question:
                    return True
    return False


class SchemaContext:
    """多知识库 schema 快照（每个 ds_id 一份缓存）。字典变更后调用 refresh()。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._snapshots: dict[int, KbSnapshot] = {}
        self._default_ds_id: int | None = None
        self._loaded = False

    # ---------- 加载 ----------
    def refresh(self, ds_id: int | None = None) -> None:
        """重新加载。ds_id 为空时刷新全部数据源。"""
        with PlatformSession() as db:
            datasource_rows = db.scalars(
                select(Datasource).order_by(Datasource.sort_no, Datasource.id)
            ).all()
            targets = [
                row for row in datasource_rows if ds_id is None or row.id == ds_id
            ]
            if ds_id is not None and not targets:
                logger.warning("刷新 schema 失败：数据源 %s 不存在", ds_id)
                return

            snapshots: dict[int, KbSnapshot] = {}
            for ds in targets:
                snapshots[ds.id] = self._load_snapshot(db, ds)

            default_row = next((row for row in datasource_rows if row.is_default), None)
            if default_row is None and datasource_rows:
                default_row = datasource_rows[0]

        with self._lock:
            if ds_id is None:
                self._snapshots = snapshots
            else:
                for key, snapshot in snapshots.items():
                    self._snapshots[key] = snapshot
            self._default_ds_id = default_row.id if default_row is not None else None
            self._loaded = True

        for snapshot in snapshots.values():
            logger.info(
                "schema 上下文已加载：知识库=%s（ds_id=%s），%s 张核心表，%s 个已审核字段，%s 个枚举，%s 条代码字典",
                snapshot.display_name,
                snapshot.ds_id,
                sum(1 for table in snapshot.tables if table.pool_status == POOL_CORE),
                sum(
                    len(table.columns)
                    for table in snapshot.tables
                    if table.pool_status == POOL_CORE
                ),
                sum(
                    len(column.enums)
                    for table in snapshot.tables
                    for column in table.columns
                ),
                sum(len(values) for values in snapshot.code_dict.values()),
            )

    def _load_snapshot(self, db, ds: Datasource) -> KbSnapshot:
        """加载单个数据源的表/字段/枚举/代码字典。"""
        table_rows = db.scalars(
            select(TableDict)
            .where(TableDict.ds_id == ds.id)
            .order_by(TableDict.pool_status.desc(), TableDict.is_common.desc(), TableDict.id)
        ).all()
        column_rows = db.scalars(
            select(ColumnDict)
            .where(
                ColumnDict.ds_id == ds.id,
                ColumnDict.review_status.in_(REVIEWED_STATUSES),
                ColumnDict.is_deprecated == 0,
            )
            .order_by(ColumnDict.id)
        ).all()
        enum_rows = db.scalars(
            select(ColumnEnum)
            .where(ColumnEnum.ds_id == ds.id, ColumnEnum.review_status == 1)
            .order_by(ColumnEnum.id)
        ).all()
        code_rows = db.scalars(
            select(CodeDict)
            .where(CodeDict.ds_id == ds.id, CodeDict.review_status == 1)
            .order_by(CodeDict.id)
        ).all()
        org_rows = db.scalars(
            select(OrgDict)
            .where(OrgDict.ds_id == ds.id, OrgDict.enabled == 1)
            .order_by(OrgDict.level, OrgDict.org_no)
        ).all()
        orgs = [
            OrgSchema(
                org_no=row.org_no,
                org_name=row.org_name,
                short_name=row.short_name,
                level=row.level,
                parent_no=row.parent_no,
                id_path=row.id_path,
                name_path=row.name_path,
            )
            for row in org_rows
        ]

        # 代码字典：code_type(小写) -> {value: name}
        code_dict: dict[str, dict[str, str]] = {}
        for row in code_rows:
            code_dict.setdefault(row.code_type.lower(), {})[row.code_value] = row.code_name

        # 字段采样枚举
        field_enums: dict[tuple[str, str], list[tuple[str, str]]] = {}
        for row in enum_rows:
            if row.enum_label:
                field_enums.setdefault((row.table_name, row.column_name), []).append(
                    (row.enum_value, row.enum_label)
                )

        columns_map: dict[str, list[ColumnSchema]] = {}
        for row in column_rows:
            resolution = resolve_column_codes(
                row.column_name,
                row.code_type,
                row.code_type_source,
                code_dict,
                field_enums.get((row.table_name, row.column_name), []),
            )
            columns_map.setdefault(row.table_name, []).append(
                ColumnSchema(
                    column_name=row.column_name,
                    business_name=row.business_name,
                    data_type=row.data_type,
                    column_comment=row.column_comment,
                    code_type=resolution.code_type,
                    code_type_source=resolution.code_type_source,
                    value_source=resolution.value_source,
                    resolved_by=resolution.resolved_by,
                    pairs=resolution.pairs,
                    hint=resolution.hint,
                    code_enums=(
                        resolution.pairs if resolution.value_source == "CODE_DICT" else []
                    ),
                    field_enums=(
                        resolution.pairs if resolution.value_source == "COLUMN_ENUM" else []
                    ),
                )
            )

        tables: list[TableSchema] = []
        whitelist: dict[str, set[str]] = {}
        order: dict[str, int] = {}
        for index, row in enumerate(table_rows):
            row_schema = (getattr(row, "schema_name", None) or "").strip()
            if not row_schema and "." in (row.table_name or ""):
                row_schema, _ = split_table_name(row.table_name)
            req_filters = parse_required_filter_cols(
                getattr(row, "required_filter_cols", None)
            )
            table = TableSchema(
                ds_id=ds.id,
                table_name=row.table_name,
                business_name=row.business_name,
                table_comment=row.table_comment,
                is_common=row.is_common,
                pool_status=row.pool_status,
                columns=columns_map.get(row.table_name, []),
                schema_name=row_schema,
                required_filter_cols=req_filters,
            )
            tables.append(table)
            order[row.table_name.lower()] = index
            if row.pool_status == POOL_CORE:
                whitelist[row.table_name] = {column.column_name for column in table.columns}

        multi = is_multi_schema(table.table_name for table in tables) or any(
            bool(table.schema_name) for table in tables
        )
        return KbSnapshot(
            ds_id=ds.id,
            name=ds.name,
            display_name=ds.display_name or ds.name,
            db_schema=ds.db_schema,
            enabled=bool(ds.enabled),
            is_default=bool(ds.is_default),
            sort_no=ds.sort_no,
            tables=tables,
            whitelist=whitelist,
            code_dict=code_dict,
            table_order=order,
            orgs=orgs,
            org_window_freq=_org_window_freq(orgs),
            default_schema=ds.db_schema or "",
            is_multi_schema=multi,
        )

    def ensure_loaded(self) -> None:
        """第一次使用时自动加载；失败只告警（返回空上下文，服务仍可用）。"""
        if self._loaded:
            return
        try:
            self.refresh()
        except Exception:  # noqa: BLE001
            logger.warning("加载 schema 上下文失败，本次使用空上下文", exc_info=True)

    # ---------- 知识库选择 ----------
    def default_ds_id(self) -> int | None:
        self.ensure_loaded()
        return self._default_ds_id

    def list_kb_snapshots(self) -> list[KbSnapshot]:
        """所有知识库快照（按 sort_no/id 排序）。"""
        self.ensure_loaded()
        return sorted(self._snapshots.values(), key=lambda snap: (snap.sort_no, snap.ds_id))

    def get_snapshot(self, ds_id: int | None = None) -> KbSnapshot | None:
        """取某个知识库快照；ds_id 为空取默认库。"""
        self.ensure_loaded()
        if ds_id is None:
            ds_id = self._default_ds_id
        if ds_id is None:
            return None
        snapshot = self._snapshots.get(ds_id)
        if snapshot is None:
            # 新数据源/新知识库：按需加载一次
            try:
                self.refresh(ds_id)
            except Exception:  # noqa: BLE001
                logger.warning("按需加载知识库 %s 失败", ds_id, exc_info=True)
            snapshot = self._snapshots.get(ds_id)
        return snapshot

    # ---------- 查询 ----------
    def get_tables(self, ds_id: int | None = None) -> list[TableSchema]:
        snapshot = self.get_snapshot(ds_id)
        return snapshot.tables if snapshot else []

    def get_whitelist(self, ds_id: int | None = None) -> dict[str, set[str]]:
        """字段白名单：{核心表名: 已审核字段名集合}，只含 pool_status=1 的表。"""
        snapshot = self.get_snapshot(ds_id)
        return snapshot.whitelist if snapshot else {}

    def get_db_schema(self, ds_id: int | None = None) -> str:
        snapshot = self.get_snapshot(ds_id)
        return snapshot.db_schema if snapshot else ""

    def get_table_display_name(self, table_name: str, ds_id: int | None = None) -> str:
        """表的中文名（没有则返回原表名）；兼容裸表名与 schema.table。"""
        snapshot = self.get_snapshot(ds_id)
        if snapshot is None:
            return table_name
        lookup = {table.table_name.lower(): table for table in snapshot.tables}
        resolved = resolve_table_name(
            table_name, {key: key for key in lookup}, snapshot.default_schema
        )
        if resolved and resolved in lookup:
            table = lookup[resolved]
            return table.business_name or table.table_name
        return table_name

    # ---------- 召回 ----------
    def recall_tables(
        self, question: str, top_n: int = RECALL_TOP_N, ds_id: int | None = None
    ) -> list[str]:
        """按问题关键词给**核心池表**打分，取 top_n 张。

        只有入池（pool_status == POOL_CORE）的表才参与召回/常用度排序：
        池外表不参与召回、不占名额；`is_common` 只在池内表之间作为加分/同分排序，
        不能凭常用度把池外表带回来（用户决策：只有入池的表才是常用表）。
        """
        snapshot = self.get_snapshot(ds_id)
        usable = [
            table
            for table in (snapshot.tables if snapshot else [])
            if table.pool_status == POOL_CORE and table.columns
        ]
        scored: list[tuple[int, TableSchema]] = []
        for table in usable:
            score = 0
            if table.business_name:
                score += 2 * keyword_overlap(question, table.business_name)
            q_lower = question.lower()
            bare_lower = bare_table_name(table.table_name).lower()
            if table.table_name.lower() in q_lower or (bare_lower and bare_lower in q_lower):
                score += 3
            score += sum(
                1
                for column in table.columns
                if column.business_name and column.business_name in question
            )
            if table.is_common:
                score += 1
            scored.append((score, table))
        scored.sort(key=lambda item: (item[0], item[1].is_common), reverse=True)
        return [table.table_name for _, table in scored[:top_n]]

    # ---------- O11-A：紧凑表目录（供 PLAN_TABLES 选表） ----------
    def build_table_catalog(self, ds_id: int | None = None, max_fields: int = 4) -> str:
        """返回核心池表目录：每表 1 行 `表名 | 中文名 | 关键字段:中文名`（字段≤max_fields，默认 4，最多 8）。

        PLAN_TABLES 的输入要控制在约 1500~2500 tokens，所以只放少量关键字段（≤8）。
        """
        snapshot = self.get_snapshot(ds_id)
        if snapshot is None:
            return "（暂无表结构知识库）"
        key_lookup = {name.lower(): index for index, name in enumerate(KEY_COLUMNS)}
        lines: list[str] = []
        for table in snapshot.tables:
            if table.pool_status != POOL_CORE or not table.columns:
                continue
            # 优先关键标识/外键列，其次按字典顺序补齐到 max_fields
            ordered_columns = sorted(
                table.columns,
                key=lambda column: (
                    0 if column.column_name.lower() in key_lookup else 1,
                    key_lookup.get(column.column_name.lower(), 999),
                ),
            )
            field_parts: list[str] = []
            for column in ordered_columns[: max(1, min(max_fields, 8))]:
                cn = (column.business_name or "").strip()[:6]
                field_parts.append(
                    f"{column.column_name}:{cn}" if cn else column.column_name
                )
            title = (table.business_name or table.table_name).strip()[:12]
            lines.append(
                f"{table.table_name} | {title} | " + ", ".join(field_parts)
            )
        return "\n".join(lines) if lines else "（暂无核心表）"

    # ---------- O6：缺失列定向反查 ----------
    def recall_columns_for_missing(
        self,
        missing_columns: list[str],
        ds_id: int | None = None,
        per_col_top_n: int = 3,
        table_columns: dict[str, set[str]] | None = None,
        glossary_tables: list[str] | None = None,
    ) -> dict[str, set[str]]:
        """按缺失列反查核心池字段：精确 +10 / 同义词 +8 / 包含 +4 / 已有表或口径表 +3 / is_common +1。

        每列最多取 per_col_top_n（≤3）个得分 ≥4 的候选；命中表自动补 KEY_COLUMNS 里存在的键列。
        """
        snapshot = self.get_snapshot(ds_id)
        if snapshot is None or not missing_columns:
            return {}
        try:
            from app.services.example_match import (
                _BUILTIN_COLUMN_SYNONYMS,
                _core_match,
                _load_glossary_groups,
                _norm,
                _strip_generic_suffix,
            )
        except Exception:  # noqa: BLE001 - 匹配辅助失败则退回精确匹配
            logger.warning("缺失列反查加载同义词辅助失败", exc_info=True)
            return {}

        raw_groups = list(_BUILTIN_COLUMN_SYNONYMS) + _load_glossary_groups(snapshot.ds_id)
        groups: list[set[str]] = []
        for group in raw_groups:
            normalized = {_norm(member) for member in group if _norm(member)}
            if normalized:
                groups.append(normalized)

        usable = [
            table
            for table in snapshot.tables
            if table.pool_status == POOL_CORE and table.columns
        ]
        if not usable:
            return {}
        usable_names = {table.table_name.lower(): table.table_name.lower() for table in usable}
        preferred_tables: set[str] = set()
        for raw_name in list((table_columns or {}).keys()) + list(glossary_tables or []):
            resolved = resolve_table_name(
                str(raw_name), usable_names, snapshot.default_schema
            )
            if resolved:
                preferred_tables.add(resolved)
            else:
                preferred_tables.add(str(raw_name).lower())
        order = {table.table_name.lower(): index for index, table in enumerate(snapshot.tables)}

        def synonym_match(target: str, group: set[str]) -> bool:
            return target in group and any(req in group for req in requested)

        def contains_match(req: str, target: str) -> bool:
            if len(req) < 2 or len(target) < 2 or req == target:
                return False
            shorter, longer = sorted((req, target), key=len)
            if shorter not in longer:
                return False
            core_a, suffix_a = _strip_generic_suffix(req)
            core_b, suffix_b = _strip_generic_suffix(target)
            if suffix_a and suffix_a == suffix_b:
                return _core_match(core_a, core_b)
            return True

        result: dict[str, set[str]] = {}
        per_col = max(1, min(int(per_col_top_n or 3), 3))
        for missing in missing_columns:
            req = _norm(missing)
            if not req:
                continue
            req_clean = req.replace("的", "")
            # 剥离「是否为 / 是否是 / 是否 / 有无」等布尔提问前缀（如「是否为远程费控」→「远程费控」），
            # 便于反查到中文名为「xxx标志」的 *_flag 字段
            req_bool_core = re.sub(r"^(?:是否为|是否是|是否|有无)", "", req_clean)
            if len(req_bool_core) < 2 or req_bool_core == req_clean:
                req_bool_core = ""
            requested = {req}
            scored: list[tuple[int, int, int, TableSchema, str]] = []
            for table_index, table in enumerate(usable):
                for column in table.columns:
                    name_n = _norm(column.column_name)
                    biz_n = _norm(column.business_name)
                    biz_clean = biz_n.replace("的", "")
                    base = 0
                    if req in (name_n, biz_n) or (req_clean and biz_clean and req_clean == biz_clean):
                        base = 10
                    elif any(
                        req in group
                        and (
                            (biz_n and biz_n in group and biz_n != req)
                            or (name_n and name_n in group and name_n != req)
                        )
                        for group in groups
                    ):
                        base = 8
                    elif (
                        contains_match(req, biz_n)
                        or contains_match(req, name_n)
                        or (req_clean and biz_clean and contains_match(req_clean, biz_clean))
                        or (
                            req_bool_core
                            and biz_clean
                            and (req_bool_core == biz_clean or contains_match(req_bool_core, biz_clean))
                        )
                    ):
                        base = 4
                    if base <= 0:
                        continue
                    score = base
                    if table.table_name.lower() in preferred_tables:
                        score += 3
                    if table.is_common:
                        score += 1
                    if score >= 4:
                        scored.append(
                            (score, -order.get(table.table_name.lower(), 999), table_index, table, column.column_name)
                        )
            if not scored:
                continue
            scored.sort(key=lambda item: (item[0], item[1], -item[2]), reverse=True)
            for _score, _ord, _idx, table, column_name in scored[:per_col]:
                result.setdefault(table.table_name, set()).add(column_name)

        # 命中表补关键标识/外键列
        for table_name in list(result):
            table = next(
                (item for item in usable if item.table_name == table_name), None
            )
            if table is None:
                continue
            for column in table.columns:
                if column.column_name.lower() in {key.lower() for key in KEY_COLUMNS}:
                    result[table_name].add(column.column_name)
        return result

    # ---------- 组织单位 ----------
    def recall_orgs(
        self, question: str, ds_id: int | None = None, max_nodes: int = MAX_ORG_NODES
    ) -> list[OrgSchema]:
        """按问题关键词动态召回组织节点（匹配节点 + 上级；没有匹配时退回 level≤2 核心单位）。"""
        snapshot = self.get_snapshot(ds_id)
        orgs = snapshot.orgs if snapshot else []
        if not orgs or not question:
            return []

        ambiguous = {
            window
            for window, count in (snapshot.org_window_freq if snapshot else {}).items()
            if count >= 3
        }
        matched = [
            org
            for org in orgs
            if _org_name_hit(org.org_name, org.short_name, question, ambiguous)
        ]
        if not matched:
            core = [org for org in orgs if (org.level or 99) <= 2]
            return core[:max_nodes]

        by_no = {org.org_no: org for org in orgs}
        selected: list[OrgSchema] = []
        seen: set[str] = set()

        def add(org: OrgSchema | None) -> None:
            if org is not None and org.org_no not in seen and len(selected) < max_nodes:
                seen.add(org.org_no)
                selected.append(org)

        for org in matched:
            add(org)
            # 上级链（用于 org_no 前缀/层级过滤）
            parent_no = _parent_no(org)
            while parent_no and len(selected) < max_nodes:
                parent = by_no.get(parent_no)
                if parent is None:
                    break
                add(parent)
                parent_no = _parent_no(parent)
            # 顶层/次顶层单位被提及时，把直接下级也带上（如"达州电力"）
            if (org.level or 99) <= 2:
                for child in orgs:
                    if _parent_no(child) == org.org_no and len(selected) < max_nodes:
                        add(child)

        return sorted(selected, key=lambda org: (org.level or 99, org.org_no))

    def build_org_text(self, question: str, ds_id: int | None = None) -> str:
        """生成注入 prompt 的【组织单位】段；没有组织数据时返回空串（demo 库自动降级）。"""
        snapshot = self.get_snapshot(ds_id)
        if snapshot is None or not snapshot.orgs:
            return ""
        nodes = self.recall_orgs(question, ds_id)
        if not nodes:
            return ""

        lines = [
            "## 组织单位（仅用于把单位名映射成 org_no 做 WHERE 过滤；展示名称请 JOIN ac_org 取 o.name，禁止 CASE 硬编码）",
            "",
            "| 单位名称 | org_no | 层级 | 上级 |",
            "|---|---|---|---|",
        ]
        for org in nodes:
            name = org.org_name
            if org.short_name and org.short_name != org.org_name:
                name = f"{org.org_name}（{org.short_name}）"
            lines.append(
                f"| {name} | {org.org_no} | {org.level if org.level is not None else '-'} | {_parent_no(org) or '-'} |"
            )
        return "\n".join(lines)

    # ---------- 拼文本 ----------
    # ---------- O7：JOIN 图谱接入 ----------
    def apply_join_graph(
        self,
        table_columns: dict[str, set[str]] | None,
        ds_id: int | None = None,
    ) -> tuple[dict[str, set[str]], str, list[dict]]:
        """调用 O7 图谱服务：补 1 跳桥接表与键字段，并返回 JOIN 关系 Markdown 段。

        开关关闭 / 无图谱库（ds1）/ 服务未加载时返回原 table_columns 与空段，零副作用。
        """
        original = {name: set(columns) for name, columns in (table_columns or {}).items()}
        if not settings.join_graph_enabled or not original:
            return original, "", []
        try:
            from app.services import join_graph as join_graph_service
        except Exception:  # noqa: BLE001 - 图谱服务未就绪时跳过
            logger.warning("O7 图谱服务不可用，跳过 JOIN 关系注入")
            return original, "", []
        try:
            new_columns, markdown, relations = join_graph_service.build_for_tables(
                original, ds_id
            )
        except Exception:  # noqa: BLE001 - 图谱失败不影响生成
            logger.warning("O7 JOIN 图谱构建失败，跳过", exc_info=True)
            return original, "", []
        merged = {
            name: set(columns) for name, columns in (new_columns or original).items()
        }
        return merged, markdown or "", relations or []

    def _resolve_pinned_table(
        self,
        snapshot: KbSnapshot,
        lookup: dict[str, TableSchema],
        bare_name: str,
    ) -> TableSchema | None:
        """解析常驻字典表：多 Schema 模式下严格只匹配 default_schema，防止命中同名异库表。"""
        if snapshot.is_multi_schema:
            if snapshot.default_schema:
                table = lookup.get(f"{snapshot.default_schema}.{bare_name}".lower())
                if table is not None:
                    return table
            return lookup.get(bare_name.lower())
        return lookup.get(bare_name.lower())

    def _pinned_columns_for(
        self,
        snapshot: KbSnapshot,
        question: str | None,
        table_names: list[str] | None,
    ) -> dict[str, set[str]]:
        """O4：当前库核心池内可常驻的基础字典表 → 精简列集合。

        显式传 table_names（修复阶段指定表）时不强加任何常驻表；
        只有核心池存在该表才生效（示例库 ds1 没有 ac_org/m_p_code → 零影响）。
        多 Schema 模式下只匹配 default_schema（如 wj_pro_epmp.ac_org），绝不误中其它 schema 的同名表。
        """
        if table_names:
            return {}
        lookup = {table.table_name.lower(): table for table in snapshot.tables}
        pinned: dict[str, set[str]] = {}
        for raw_name, columns in PINNED_DICT_TABLES.items():
            table = self._resolve_pinned_table(snapshot, lookup, raw_name)
            if table is not None and table.pool_status == POOL_CORE and table.columns:
                pinned[table.table_name] = set(columns)
        if question and any(word in question for word in PINNED_CONS_KEYWORDS):
            table = self._resolve_pinned_table(snapshot, lookup, PINNED_CONS_TABLE)
            if table is not None and table.pool_status == POOL_CORE and table.columns:
                pinned[table.table_name] = set(PINNED_CONS_CORE_COLUMNS)
        return pinned

    def build_schema_text(
        self,
        table_names: list[str] | None = None,
        question: str | None = None,
        ds_id: int | None = None,
        table_columns: dict[str, set[str]] | None = None,
        fallback_limit: int | None = None,
        extra_tables: list[str] | None = None,
    ) -> str:
        """拼出注入 prompt 的 schema 文本（格式见 docs/03 §3），只含核心表。

        table_columns 不传时行为与旧版完全一致；传入时表示「案例驱动裁剪」：
        - 指定表必须 pool_status=1，只渲染 table_columns 里的字段（含 JOIN 键）
        - 未指定表仍按原逻辑（全量/召回）补兜底；预算超限先丢兜底，强制表尽量保留
        - O6：fallback_limit 控制兜底整表数量（0=不补）；extra_tables 优先作为兜底表
        """
        snapshot = self.get_snapshot(ds_id)
        if snapshot is None:
            return "## 数据库：MySQL 5.7\n\n（暂无表结构知识库，请先在管理端导入字典）"

        if table_columns:
            trimmed = self._build_trimmed_schema_text(
                snapshot,
                table_columns,
                table_names,
                question,
                fallback_limit=fallback_limit,
                extra_tables=extra_tables,
            )
            if trimmed is not None:
                return trimmed

        selected = self._select_tables(snapshot, table_names, question)
        pinned = self._pinned_columns_for(snapshot, question, table_names)
        if not selected and not pinned:
            return (
                f"## 数据库：MySQL 5.7，库名 {snapshot.db_schema}\n\n"
                "（该知识库暂无核心表，请在管理端把表加入表池）"
            )

        header = f"## 数据库：MySQL 5.7，库名 {snapshot.db_schema}"
        core_tables = [t for t in snapshot.tables if t.pool_status == POOL_CORE and t.columns]
        budget = schema_token_budget(len(core_tables))
        lookup = {table.table_name.lower(): table for table in snapshot.tables}
        selected_names = {table.table_name.lower() for table in selected}
        pinned_names = {name.lower() for name in pinned}
        pinned_dict_names = {name.lower() for name in PINNED_DICT_TABLES}

        # 常驻字典表放最前；已被召回/选中的常驻表不重复输出
        ordered: list[TableSchema] = []
        for name in pinned:
            table = lookup.get(name.lower())
            if table is not None:
                ordered.append(table)
        for table in selected:
            if table.table_name.lower() not in pinned_names:
                ordered.append(table)

        trim_map: dict[str, set[str]] = {}
        for name, columns in pinned.items():
            key = name.lower()
            if bare_table_name(key).lower() in pinned_dict_names:
                # ac_org / m_p_code（含多 Schema 下的 default_schema.ac_org）：始终只渲染精简列
                trim_map[key] = set(columns)
            elif key not in selected_names:
                # m_c_cons 未被召回/案例选中时才按常驻核心列裁剪
                trim_map[key] = set(columns)

        text = header
        truncated: list[str] = []
        # 同一个枚举列表在多个字段/表重复出现时只展开一次，后面引用即可（省大量 token）
        enum_cache: dict[tuple[tuple[str, str], ...], str] = {}
        for index, table in enumerate(ordered):
            name_key = table.table_name.lower()
            candidate = text + "\n\n" + self._render_table(
                table,
                enum_cache,
                columns=trim_map.get(name_key),
                question=question or "",
            )
            is_pinned = name_key in pinned_names
            if not is_pinned and estimate_tokens(candidate) > budget and text != header:
                truncated = [item.table_name for item in ordered[index:]]
                logger.warning(
                    "schema 文本超过 %s tokens（预算 %s），后续 %s 张表已截断：%s",
                    estimate_tokens(candidate),
                    budget,
                    len(truncated),
                    "、".join(truncated),
                )
                break
            text = candidate

        # O7：非案例模式（未指定 table_names）也接入 JOIN 图谱：
        # 对实际渲染表集合补 1 跳桥接表（精简键列追加渲染），并把关系段附在 schema 末尾。
        # 示例库 ds_id=1 无图谱 → apply_join_graph 返回原样 + 空段，输出 100% 不变。
        injected = len(ordered) - len(truncated)
        rendered_tables = ordered[: max(injected, 0)]
        join_markdown = ""
        join_relations: list[dict] = []
        added_bridges: list[str] = []
        if (
            not table_names
            and settings.join_graph_enabled
            and len(rendered_tables) >= 2
        ):
            rendered_cols = {
                table.table_name: set(
                    trim_map.get(table.table_name.lower())
                    or {column.column_name for column in table.columns}
                )
                for table in rendered_tables
            }
            graph_columns, join_markdown, join_relations = self.apply_join_graph(
                rendered_cols, snapshot.ds_id
            )
            rendered_names = {table.table_name.lower() for table in rendered_tables}
            lookup_names = {key: key for key in lookup}
            for raw_name, raw_cols in (graph_columns or {}).items():
                resolved_key = resolve_table_name(
                    str(raw_name), lookup_names, snapshot.default_schema
                )
                key = resolved_key or str(raw_name).lower()
                if key in rendered_names:
                    continue
                table = lookup.get(key)
                if table is None or table.pool_status != POOL_CORE or not table.columns:
                    continue
                columns = {str(column) for column in (raw_cols or set()) if str(column)}
                if not columns:
                    continue
                text += "\n\n" + self._render_table(
                    table,
                    enum_cache,
                    columns=columns,
                    question=question or "",
                )
                added_bridges.append(table.table_name)
                rendered_names.add(key)
            if join_markdown:
                text += "\n\n" + join_markdown

        if estimate_tokens(text) > budget:
            logger.warning(
                "schema 文本超过 %s tokens（预算 %s，常驻字典表优先保留）",
                estimate_tokens(text),
                budget,
            )
        logger.info(
            "schema 组装：知识库=%s，核心表 %s 张，实际注入 %s 张（常驻字典表 %s 张：%s），"
            "桥接表 %s，JOIN 关系 %s 条，%s tokens（预算 %s），截断 %s 张%s",
            snapshot.display_name,
            len(core_tables),
            injected,
            sum(1 for item in ordered[:injected] if item.table_name.lower() in pinned_names),
            "、".join(table.table_name for table in ordered if table.table_name.lower() in pinned_names),
            "、".join(added_bridges) or "无",
            len(join_relations),
            estimate_tokens(text),
            budget,
            len(truncated),
            f"（{'、'.join(truncated)}）" if truncated else "",
        )
        return text

    def _build_trimmed_schema_text(
        self,
        snapshot: KbSnapshot,
        table_columns: dict[str, set[str]],
        table_names: list[str] | None,
        question: str | None,
        fallback_limit: int | None = None,
        extra_tables: list[str] | None = None,
    ) -> str | None:
        """案例驱动：强制表只渲染引用列闭包，再补兜底表（预算超限先丢兜底）。"""
        lookup = {table.table_name.lower(): table for table in snapshot.tables}
        lookup_names = {key: key for key in lookup}

        # 先收案例强制表（必须核心池），再并入 O4 常驻字典表
        case_columns: dict[str, set[str]] = {}
        case_order: list[str] = []
        for raw_name, raw_columns in table_columns.items():
            resolved_key = resolve_table_name(
                str(raw_name), lookup_names, snapshot.default_schema
            )
            table = lookup.get(resolved_key) if resolved_key else None
            if table is None:
                logger.warning("案例表 %s 不在当前知识库字典里，已跳过", raw_name)
                continue
            if table.pool_status != POOL_CORE or not table.columns:
                logger.warning("案例表 %s 不在核心池（pool_status=%s），已跳过", table.table_name, table.pool_status)
                continue
            columns = {str(column) for column in (raw_columns or set()) if column}
            if not columns:
                continue
            key = table.table_name
            if key not in case_columns:
                case_columns[key] = set()
                case_order.append(key)
            case_columns[key].update(columns)

        pinned = self._pinned_columns_for(snapshot, question, table_names)
        pinned_keys: list[str] = []
        for name, columns in pinned.items():
            table = lookup.get(name.lower())
            if table is None:
                continue
            key = table.table_name
            # 常驻列与案例列取并集（不丢案例字段）
            if key in case_columns:
                case_columns[key].update(columns)
            else:
                case_columns[key] = set(columns)
                case_order.append(key)
            pinned_keys.append(key)

        # O7：对最终注入表集（案例闭包 ∪ 常驻字典表）补 1 跳桥接表与键字段
        graph_input = {key: set(case_columns[key]) for key in case_order}
        graph_columns, join_markdown, join_relations = self.apply_join_graph(
            graph_input, snapshot.ds_id
        )
        bridge_tables: list[str] = []
        for raw_name, raw_cols in graph_columns.items():
            resolved_key = resolve_table_name(
                str(raw_name), lookup_names, snapshot.default_schema
            )
            table = lookup.get(resolved_key) if resolved_key else None
            if table is None or table.pool_status != POOL_CORE or not table.columns:
                continue
            key = table.table_name
            cols = {str(column) for column in (raw_cols or set()) if column}
            if key not in case_columns:
                case_columns[key] = set()
                case_order.append(key)
                bridge_tables.append(key)
            case_columns[key].update(cols)

        forced_order = [key for key in pinned_keys if key in case_columns] + [
            key for key in case_order if key not in pinned_keys
        ]
        if not forced_order:
            logger.warning("案例引用表全部不在核心池，回退原有 schema 注入")
            return None
        forced = [(lookup[key.lower()], case_columns[key]) for key in forced_order]

        forced_names = {table.table_name.lower() for table, _ in forced}
        fallback = [
            table
            for table in self._select_tables(snapshot, table_names, question)
            if table.table_name.lower() not in forced_names
        ]
        # O6：口径关联表优先作为兜底；fallback_limit 控制兜底整表数量（0=不补）
        if extra_tables:
            priority: list[TableSchema] = []
            seen = set(forced_names)
            for raw_name in extra_tables:
                resolved_key = resolve_table_name(
                    str(raw_name), lookup_names, snapshot.default_schema
                )
                table = lookup.get(resolved_key) if resolved_key else None
                if (
                    table is not None
                    and table.pool_status == POOL_CORE
                    and table.columns
                    and table.table_name.lower() not in seen
                ):
                    priority.append(table)
                    seen.add(table.table_name.lower())
            extra_rest = [
                table for table in fallback if table.table_name.lower() not in seen
            ]
            fallback = priority + extra_rest
        if fallback_limit is not None:
            fallback = fallback[: max(int(fallback_limit), 0)]

        header = f"## 数据库：MySQL 5.7，库名 {snapshot.db_schema}"
        core_tables = [t for t in snapshot.tables if t.pool_status == POOL_CORE and t.columns]
        budget = schema_token_budget(len(core_tables))
        enum_cache: dict[tuple[tuple[str, str], ...], str] = {}
        text = header
        trimmed_field_count = 0

        # 1) 强制表：常驻字典表 + 案例相关表（含 JOIN 键）优先保留
        for table, columns in forced:
            text += "\n\n" + self._render_table(
                table, enum_cache, columns=columns, question=question or ""
            )
            trimmed_field_count += len(
                [c for c in table.columns if c.column_name.lower() in {x.lower() for x in columns}]
            )
        if estimate_tokens(text) > budget:
            logger.warning(
                "案例强制表 schema 已超预算 %s tokens（预算 %s），仍按案例保留：%s",
                estimate_tokens(text),
                budget,
                "、".join(table.table_name for table, _ in forced),
            )

        # 2) 兜底表：超预算先丢，不影响强制表
        added: list[str] = []
        truncated: list[str] = []
        for index, table in enumerate(fallback):
            candidate = text + "\n\n" + self._render_table(
                table, enum_cache, question=question or ""
            )
            if estimate_tokens(candidate) > budget:
                truncated = [item.table_name for item in fallback[index:]]
                break
            text = candidate
            added.append(table.table_name)

        # 3) O7：JOIN 关系段附在 schema 末尾（优先保留，不参与兜底裁剪）
        if join_markdown:
            text += "\n\n" + join_markdown
            if estimate_tokens(text) > budget:
                logger.warning(
                    "JOIN 关系段使 schema 超过预算 %s tokens（仍保留关系段，共 %s 条边）",
                    budget,
                    len(join_relations),
                )

        logger.info(
            "schema 组装（案例裁剪）：知识库=%s，强制表 %s 张（%s），桥接表 %s，JOIN 关系 %s 条，"
            "裁剪字段 %s 个，兜底表 %s 张，%s tokens（预算 %s），丢弃兜底 %s 张%s",
            snapshot.display_name,
            len(forced),
            "、".join(table.table_name for table, _ in forced),
            "、".join(bridge_tables) or "无",
            len(join_relations),
            trimmed_field_count,
            len(added),
            estimate_tokens(text),
            budget,
            len(truncated),
            f"（{'、'.join(truncated)}）" if truncated else "",
        )
        return text

    def _select_tables(
        self,
        snapshot: KbSnapshot,
        table_names: list[str] | None,
        question: str | None,
    ) -> list[TableSchema]:
        """按优先级从核心表（pool_status=1）里选要注入的表。"""
        usable = [
            table
            for table in snapshot.tables
            if table.pool_status == POOL_CORE and table.columns
        ]
        if not usable:
            return []

        if table_names:
            usable_names = {table.table_name.lower(): table.table_name.lower() for table in usable}
            wanted: set[str] = set()
            for name in table_names:
                resolved = resolve_table_name(
                    str(name), usable_names, snapshot.default_schema
                )
                if resolved:
                    wanted.add(resolved)
                else:
                    wanted.add(str(name).lower())
            selected = [table for table in usable if table.table_name.lower() in wanted]
            if selected:
                return self._sort_by_priority(snapshot, selected)
            logger.warning("指定的表都不在核心表池里：%s，退回自动选择", table_names)

        if question and len(usable) > FULL_INJECT_TABLE_LIMIT:
            recalled = set(self.recall_tables(question, ds_id=snapshot.ds_id))
            selected = [table for table in usable if table.table_name in recalled]
            if selected:
                return self._sort_by_priority(snapshot, selected)

        return self._sort_by_priority(snapshot, usable)

    def _sort_by_priority(
        self, snapshot: KbSnapshot, tables: list[TableSchema]
    ) -> list[TableSchema]:
        """常用表优先，其次按字典里的原始顺序。"""
        return sorted(
            tables,
            key=lambda table: (
                0 if table.is_common else 1,
                snapshot.table_order.get(table.table_name.lower(), 999),
            ),
        )

    def _render_table(
        self,
        table: TableSchema,
        enum_cache: dict[tuple[tuple[str, str], ...], str] | None = None,
        columns: set[str] | None = None,
        question: str = "",
    ) -> str:
        """渲染一张表：### 表名 —— 中文名 + 字段表格。

        columns 不为空时只渲染这些字段（案例引用列闭包）；缺失字段忽略并 warning。
        只注入 business_name 短名和枚举，**不注入 column_comment 长文**
        （真实库注释常是 "1) 2) 3)" 几千 token 的说明，会把 schema 预算吃光）。
        相同枚举列表只展开一次，后续字段引用"枚举同上"，避免重复值浪费 token。
        O1：字段枚举超过 settings.max_inline_enum_items（默认 20）时，不整段展开，
        改为按 question 命中筛选（最多 15 项）+ m_p_code 提示；elecTypeCode 保留全部命中项。
        """
        if enum_cache is None:
            enum_cache = {}
        rendered_columns = table.columns
        if columns is not None:
            wanted = {str(column).lower() for column in columns}
            rendered_columns = [
                column for column in table.columns if column.column_name.lower() in wanted
            ]
            missing = wanted - {column.column_name.lower() for column in table.columns}
            if missing:
                logger.warning(
                    "案例引用的字段在字典 %s 中不存在，已忽略：%s",
                    table.table_name,
                    "、".join(sorted(missing)),
                )
        title = table.business_name or table.table_name
        header_line = f"### {table.table_name} —— {title}"
        if table.required_filter_cols:
            header_line += f" [大表必填过滤字段: {'/'.join(table.required_filter_cols)}]"
        lines = [header_line]
        lines.append("| 字段 | 中文名 | 类型 | 说明 |")
        missing_cn = False
        max_inline = max(int(settings.max_inline_enum_items or 20), 1)
        for column in rendered_columns:
            if not column.business_name:
                missing_cn = True
            description = ""
            if column.enums:
                pairs = tuple((str(value), str(label)) for value, label in column.enums if label)
                if pairs:
                    if len(pairs) <= max_inline:
                        if pairs in enum_cache:
                            description = f"枚举同上（同 {enum_cache[pairs]}）"
                        else:
                            enum_cache[pairs] = f"{table.table_name}.{column.column_name}"
                            description = "枚举：" + ", ".join(
                                f"{value}={label}" for value, label in pairs
                            )
                    else:
                        description = self._render_large_enum(column, pairs, question or "")
            lines.append(
                f"| {column.column_name} | {column.business_name or '-'} | "
                f"{column.data_type or '-'} | {description} |"
            )
        if missing_cn:
            lines.append("（注：本表字段名为拼音缩写）")
        return "\n".join(lines)

    def _render_large_enum(
        self,
        column: ColumnSchema,
        pairs: tuple[tuple[str, str], ...],
        question: str,
    ) -> str:
        """O1：超大枚举的折叠/局部展开说明。"""
        total = len(pairs)
        code_type = (column.code_type or "").strip()
        # COLUMN_ENUM（字段采样，无 code_type）没有中央代码表：保留前 15 项
        if not code_type or column.value_source == "COLUMN_ENUM":
            shown = ", ".join(f"{value}={label}" for value, label in pairs[:_ENUM_HIT_LIMIT])
            return f"枚举：{shown}；...（共{total}项）"
        hits = _enum_hits(pairs, question)
        if code_type.lower() in _ENUM_FULL_HIT_WHITELIST:
            if hits:
                shown = ", ".join(f"{value}={label}" for value, label in hits)
                return (
                    f"部分命中枚举：{shown}；完整代码见 "
                    f"m_p_code(code_type='{code_type}', 共{total}项)，展示中文请 JOIN m_p_code"
                )
            major = _major_enum_pairs(pairs)
            if major:
                shown = ", ".join(f"{value}={label}" for value, label in major)
                return (
                    f"大类码枚举：{shown}；完整代码见 "
                    f"m_p_code(code_type='{code_type}', 共{total}项)，展示中文请 JOIN m_p_code"
                )
            return (
                f"代码表 m_p_code(code_type='{code_type}', 共{total}项)，"
                "展示中文请 JOIN m_p_code"
            )
        if hits:
            shown = ", ".join(
                f"{value}={label}" for value, label in hits[:_ENUM_HIT_LIMIT]
            )
            return (
                f"部分命中枚举：{shown}；完整代码见 "
                f"m_p_code(code_type='{code_type}', 共{total}项)，展示中文请 JOIN m_p_code"
            )
        return (
            f"代码表 m_p_code(code_type='{code_type}', 共{total}项)，"
            "展示中文请 JOIN m_p_code"
        )


# 全局单例：应用启动时 refresh() 一次；管理端改字典后调用 refresh()
schema_context = SchemaContext()
