"""知识库类表：表字典、字段字典、枚举字典、口径字典、SQL 范例库。

字段与 docs/08-数据库DDL.sql 逐字对应。
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, Integer, String, Text, text
from sqlalchemy.dialects.mysql import MEDIUMTEXT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class TableDict(Base):
    """表字典：数据库里有哪些表、中文名、是否常用。"""

    __tablename__ = "t_table_dict"
    __table_args__ = (
        Index("uk_ds_tbl", "ds_id", "table_name", unique=True),
        Index("idx_tbl_name", "table_name"),
        Index("idx_ds_schema", "ds_id", "schema_name"),
        {"comment": "表字典"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ds_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="数据源 id")
    schema_name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="",
        server_default=text("''"),
        comment="所属库/Schema名，如 wj_pro_epmp",
    )
    table_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="库里的表名")
    required_filter_cols: Mapped[str | None] = mapped_column(
        String(255),
        default=None,
        comment="大表必填过滤字段，逗号分隔，命中任一即可",
    )
    table_comment: Mapped[str | None] = mapped_column(
        String(512), default=None, comment="库里原始注释（真实库多为空）"
    )
    business_name: Mapped[str | None] = mapped_column(
        String(255), default=None, comment="中文名（AI 建议或人工填）"
    )
    column_count: Mapped[int | None] = mapped_column(Integer, default=None, comment="字段数")
    is_common: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("0"), comment="常用表，注入 prompt 时优先"
    )
    pool_status: Mapped[int] = mapped_column(
        TINYINT,
        nullable=False,
        server_default=text("0"),
        comment="0未纳入 1核心表(注入prompt) 2关注(可见不注入)",
    )
    source: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="SYNC", comment="SYNC连库/DDL导入/SQL反推"
    )
    sync_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="同步时间"
    )


class ColumnDict(Base):
    """字段字典：每个字段的中文名与审核状态。"""

    __tablename__ = "t_column_dict"
    __table_args__ = (
        Index("uk_ds_col", "ds_id", "table_name", "column_name", unique=True),
        Index("idx_col_name", "column_name"),
        Index("idx_review", "review_status"),
        Index("idx_code_type", "code_type"),
        {"comment": "字段字典"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ds_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="数据源 id")
    table_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="表名")
    column_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="字段名")
    data_type: Mapped[str | None] = mapped_column(
        String(64), default=None, comment="如 varchar(32) / decimal(16,2)"
    )
    column_comment: Mapped[str | None] = mapped_column(String(512), default=None, comment="库里原始注释")
    business_name: Mapped[str | None] = mapped_column(
        String(255), default=None, comment="中文名（审核通过后生效）"
    )
    ai_suggest: Mapped[str | None] = mapped_column(
        String(255), default=None, comment="AI 生成的中文名草案"
    )
    review_status: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("0"), comment="0待审 1通过 2拒绝 3人工覆盖"
    )
    is_enum: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("0"), comment="是否枚举字段（决定是否采样取值）"
    )
    source: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="SYNC", comment="SYNC连库/DDL导入/SQL反推"
    )
    is_generated: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("0"), comment="生成列，不可用于 WHERE/INSERT"
    )
    is_deprecated: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("0"), comment="注释标注已废弃"
    )
    code_type: Mapped[str | None] = mapped_column(
        String(64), default=None, comment="该字段对应的代码类型（如 psVoltCode）；NULL=非枚举或未映射"
    )
    code_type_source: Mapped[str | None] = mapped_column(
        String(16), default=None, comment="映射来源：SQL反推/SYNC/AI/人工"
    )
    sync_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="同步时间"
    )


class ColumnEnum(Base):
    """枚举字典：代码型字段的取值含义，如 gds 的 YC=城东。"""

    __tablename__ = "t_column_enum"
    __table_args__ = (
        Index("uk_enum", "ds_id", "table_name", "column_name", "enum_value", unique=True),
        {"comment": "枚举值字典"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ds_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="数据源 id")
    table_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="表名")
    column_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="字段名")
    enum_value: Mapped[str] = mapped_column(String(128), nullable=False, comment="库里存的值，如 01 / YC")
    enum_label: Mapped[str | None] = mapped_column(
        String(255), default=None, comment="中文含义，如 居民 / 城东"
    )
    label_source: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="AUTO", comment="AUTO采样 / LLM建议 / MANUAL人工"
    )
    review_status: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("0"), comment="0待审 1通过 2拒绝 3人工覆盖"
    )
    row_count: Mapped[int | None] = mapped_column(BigInteger, default=None, comment="采样时该取值行数")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="创建时间"
    )


class Glossary(Base):
    """口径字典：业务术语 → 定义 + SQL 片段，例如"欠费 = qfje > 0"。"""

    __tablename__ = "t_glossary"
    __table_args__ = (
        Index("uk_term_ds", "term", "ds_id", unique=True),
        {"comment": "业务口径字典"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ds_id: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default=text("0"), comment="0=全局通用 其他=库专属"
    )
    term: Mapped[str] = mapped_column(String(64), nullable=False, comment="术语，如 欠费")
    synonyms: Mapped[str | None] = mapped_column(
        String(255), default=None, comment="同义词，逗号分隔：欠缴,欠费金额"
    )
    definition: Mapped[str] = mapped_column(String(1024), nullable=False, comment="中文定义")
    sql_hint: Mapped[str | None] = mapped_column(
        Text, default=None, comment="对应过滤/字段片段，如 c_ysdf.qfje > 0"
    )
    related_tables: Mapped[str | None] = mapped_column(String(255), default=None, comment="相关表，逗号分隔")
    enabled: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("1"), comment="是否启用"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
        comment="更新时间",
    )


class SqlExample(Base):
    """SQL 范例库：few-shot 语料，系统的"越用越准"靠它。"""

    __tablename__ = "t_sql_example"
    __table_args__ = (
        Index("idx_domain", "domain", "enabled"),
        Index("idx_usage", "usage_count"),
        {"comment": "SQL 范例库"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ds_id: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default=text("1"), comment="所属知识库"
    )
    question: Mapped[str] = mapped_column(
        String(512), nullable=False, comment="这条 SQL 回答什么问题（人工审核过才启用）"
    )
    sql_text: Mapped[str] = mapped_column(MEDIUMTEXT, nullable=False, comment="SQL 原文")
    tables_used: Mapped[str | None] = mapped_column(String(512), default=None, comment="用到的表，逗号分隔")
    domain: Mapped[str | None] = mapped_column(
        String(64), default=None, comment="客户档案/电费/电量/计量/台区/其他"
    )
    source: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="GENERATED", comment="IMPORT导入/GENERATED生成/MANUAL手写"
    )
    verified: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("0"), comment="是否试跑验证通过"
    )
    enabled: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("1"), comment="是否启用"
    )
    usage_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0"), comment="被检索使用次数"
    )
    created_by: Mapped[str | None] = mapped_column(String(64), default=None, comment="创建人")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
        comment="更新时间",
    )


class CodeDict(Base):
    """代码字典（权威枚举）：有中央代码表的库直接同步，ds_id + code_type/value → name。"""

    __tablename__ = "t_code_dict"
    __table_args__ = (
        Index("uk_ds_type_value", "ds_id", "code_type", "code_value", unique=True),
        Index("idx_type", "ds_id", "code_type"),
        {"comment": "代码字典（权威枚举）"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ds_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="数据源/知识库 id")
    code_type: Mapped[str] = mapped_column(String(64), nullable=False, comment="代码分类，如 elecTypeCode")
    code_value: Mapped[str] = mapped_column(String(64), nullable=False, comment="代码值，如 905")
    code_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="代码名称")
    parent_value: Mapped[str | None] = mapped_column(String(64), default=None, comment="上级代码（多级代码）")
    source: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="SYNC", comment="SYNC/DDL/MANUAL"
    )
    review_status: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("1"), comment="1通过 0待审"
    )
    sync_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="同步时间"
    )


class OrgDict(Base):
    """组织字典：单位名称 → org_no（对应 ac_org.id），用于组织范围过滤。"""

    __tablename__ = "t_org_dict"
    __table_args__ = (
        Index("uk_ds_org", "ds_id", "org_no", unique=True),
        Index("idx_org_name", "ds_id", "org_name"),
        {"comment": "组织字典（单位名称→org_no 映射）"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ds_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="所属知识库")
    org_no: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="组织/单位编码，对应 ac_org.id"
    )
    org_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="单位名称")
    short_name: Mapped[str | None] = mapped_column(String(128), default=None, comment="简称")
    level: Mapped[int | None] = mapped_column(Integer, default=None, comment="层级：1 最高")
    parent_no: Mapped[str | None] = mapped_column(
        String(32), default=None, comment="上级 org_no（由 id_path 解析）"
    )
    id_path: Mapped[str | None] = mapped_column(
        String(512), default=None, comment="层级路径，如 510/51001/5100150/"
    )
    name_path: Mapped[str | None] = mapped_column(
        String(1024), default=None, comment="名称路径，如 四川/达州/永安"
    )
    enabled: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("1"), comment="是否启用"
    )
    sync_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="同步时间"
    )
