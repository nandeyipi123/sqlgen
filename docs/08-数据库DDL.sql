-- =============================================================
-- SQLGen 平台库 DDL（唯一事实来源 / Single Source of Truth）
-- 库名: sqlgen    字符集: utf8mb4    时区: +08:00    MySQL 8.0+
-- 版本: v2.1  2026-11-12
--
-- 使用方式（后端智能体）：
--   1. 本文件是 Alembic 0001_init.py 的唯一依据，字段名/类型/索引逐字照抄
--   2. 数据库列名：下划线命名（sql_template）
--   3. 接口 JSON：小驼峰（sqlTemplate），由 Pydantic alias 转换，契约见 docs/04
--   4. 故意不建的 v1 遗留表：t_template / t_category / t_favorite / t_generate_log
-- =============================================================

SET NAMES utf8mb4;

-- -------------------------------------------------------------
-- 1. 系统配置（键值对模型，便于扩展，不用为新配置项做迁移）
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_app_config (
  config_key   VARCHAR(64)   NOT NULL COMMENT '配置键',
  config_value VARCHAR(1024) NOT NULL COMMENT '配置值',
  remark       VARCHAR(255)  DEFAULT NULL COMMENT '说明',
  updated_at   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (config_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='系统配置';

-- 种子键（由 Alembic 0002_seed 写入；密码用 bcrypt 运行时生成哈希）
--   login_password      = bcrypt('sqlgen@2026')
--   admin_password      = bcrypt('admin@2026')
--   exec_verify_mode    = AUTO            AUTO | MANUAL | OFF
--   daily_token_budget  = 2000000
--   llm_model           = deepseek-chat
--   llm_base_url        = https://api.deepseek.com
--   app_title           = 电力营销 SQL 助手

-- -------------------------------------------------------------
-- 2. 业务库数据源（营销系统只读连接）
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_datasource (
  id               BIGINT       NOT NULL AUTO_INCREMENT,
  name             VARCHAR(64)  NOT NULL COMMENT '数据源名称，如 本地示例库',
  db_type          VARCHAR(16)  NOT NULL DEFAULT 'mysql',
  jdbc_url         VARCHAR(512) NOT NULL COMMENT '如 mysql+pymysql://sqlgen_ro:***@127.0.0.1:3306/demo_marketing',
  username         VARCHAR(64)  NOT NULL,
  password_enc     VARCHAR(255) NOT NULL COMMENT '加密后的密码（M3 实现 Fernet 加解密；M1 可明文占位）',
  db_schema        VARCHAR(64)  NOT NULL COMMENT '业务库名，用于读 information_schema',
  read_only_checked TINYINT     NOT NULL DEFAULT 0 COMMENT '是否已校验只读权限',
  is_default       TINYINT      NOT NULL DEFAULT 0,
  last_sync_at     DATETIME     DEFAULT NULL,
  exec_verify_mode VARCHAR(16)  DEFAULT NULL COMMENT '库级试跑档位 AUTO/SCHEMA/MANUAL/OFF；NULL=继承全局（M11 0006 新增）',
  display_name     VARCHAR(64)  DEFAULT NULL COMMENT '界面显示名，如 营销库(epmp)（M7 新增）',
  sort_no          INT          NOT NULL DEFAULT 0,
  enabled          TINYINT      NOT NULL DEFAULT 1,
  created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='业务库数据源';

-- -------------------------------------------------------------
-- 3. 表字典
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_table_dict (
  id            BIGINT       NOT NULL AUTO_INCREMENT,
  ds_id         BIGINT       NOT NULL,
  table_name    VARCHAR(128) NOT NULL,
  table_comment VARCHAR(512) DEFAULT NULL COMMENT '库里原始注释（真实库多为空）',
  business_name VARCHAR(255) DEFAULT NULL COMMENT '中文名（AI 建议或人工填）',
  column_count  INT          DEFAULT NULL,
  is_common     TINYINT      NOT NULL DEFAULT 0 COMMENT '常用表，注入 prompt 时优先',
  sync_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_ds_tbl (ds_id, table_name),
  KEY idx_tbl_name (table_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='表字典';

-- -------------------------------------------------------------
-- 4. 字段字典
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_column_dict (
  id             BIGINT       NOT NULL AUTO_INCREMENT,
  ds_id          BIGINT       NOT NULL,
  table_name     VARCHAR(128) NOT NULL,
  column_name    VARCHAR(128) NOT NULL,
  data_type      VARCHAR(64)  DEFAULT NULL COMMENT '如 varchar(32) / decimal(16,2)',
  column_comment VARCHAR(512) DEFAULT NULL,
  business_name  VARCHAR(255) DEFAULT NULL COMMENT '中文名（审核通过后生效）',
  ai_suggest     VARCHAR(255) DEFAULT NULL COMMENT 'AI 生成的中文名草案',
  review_status  TINYINT      NOT NULL DEFAULT 0 COMMENT '0待审 1通过 2拒绝 3人工覆盖',
  is_enum        TINYINT      NOT NULL DEFAULT 0 COMMENT '是否枚举字段（决定是否采样取值）',
  code_type      VARCHAR(64)  DEFAULT NULL COMMENT '该字段对应的代码类型（如 psVoltCode）；NULL=非枚举或未映射（M14 0007 新增）',
  code_type_source VARCHAR(16) DEFAULT NULL COMMENT 'SQL反推 / SYNC / AI / MANUAL（M14）',
  sync_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_ds_col (ds_id, table_name, column_name),
  KEY idx_col_name (column_name),
  KEY idx_review (review_status),
  KEY idx_code_type (code_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='字段字典';

-- -------------------------------------------------------------
-- 5. 枚举值字典（代码型字段的取值含义）
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_column_enum (
  id            BIGINT       NOT NULL AUTO_INCREMENT,
  ds_id         BIGINT       NOT NULL,
  table_name    VARCHAR(128) NOT NULL,
  column_name   VARCHAR(128) NOT NULL,
  enum_value    VARCHAR(128) NOT NULL COMMENT '库里存的值，如 01 / YC',
  enum_label    VARCHAR(255) DEFAULT NULL COMMENT '中文含义，如 居民 / 城东',
  label_source  VARCHAR(16)  NOT NULL DEFAULT 'AUTO' COMMENT 'AUTO采样 / LLM建议 / MANUAL人工',
  review_status TINYINT      NOT NULL DEFAULT 0 COMMENT '0待审 1通过 2拒绝 3人工覆盖',
  row_count     BIGINT       DEFAULT NULL COMMENT '采样时该取值行数',
  created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_enum (ds_id, table_name, column_name, enum_value)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='枚举值字典';

-- -------------------------------------------------------------
-- 6. 业务口径字典（术语 → 定义 + SQL 片段）
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_glossary (
  id             BIGINT        NOT NULL AUTO_INCREMENT,
  ds_id          BIGINT        NOT NULL DEFAULT 0 COMMENT '0=全局通用口径，其他=知识库专属（M7/M8 新增）',
  term           VARCHAR(64)   NOT NULL COMMENT '术语，如 欠费',
  synonyms       VARCHAR(255)  DEFAULT NULL COMMENT '同义词，逗号分隔：欠缴,欠费金额',
  definition     VARCHAR(1024) NOT NULL COMMENT '中文定义',
  sql_hint       TEXT          DEFAULT NULL COMMENT '对应过滤/字段片段，如 c_ysdf.qfje > 0',
  related_tables VARCHAR(255)  DEFAULT NULL,
  enabled        TINYINT       NOT NULL DEFAULT 1,
  created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_term_ds (term, ds_id)   -- M8：原 uk_term(term) 已改为 (term, ds_id)，同名不同库可共存
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='业务口径字典';

-- M7/M8 增量（已在 0003/0004 迁移中生效，此处为最终形态）
-- 检索规则：ds_id=当前库 优先；ds_id=0 全局兜底；同名时库专属覆盖全局

-- -------------------------------------------------------------
-- 7. SQL 范例库（few-shot 语料，系统的"越用越准"靠它）
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_sql_example (
  id            BIGINT       NOT NULL AUTO_INCREMENT,
  question      VARCHAR(512) NOT NULL COMMENT '这条 SQL 回答什么问题（人工审核过才启用）',
  sql_text      MEDIUMTEXT   NOT NULL,
  tables_used   VARCHAR(512) DEFAULT NULL,
  domain        VARCHAR(64)  DEFAULT NULL COMMENT '客户档案/电费/电量/计量/台区/其他',
  source        VARCHAR(16)  NOT NULL DEFAULT 'GENERATED' COMMENT 'IMPORT导入/GENERATED生成/MANUAL手写',
  verified      TINYINT      NOT NULL DEFAULT 0 COMMENT '是否试跑验证通过',
  enabled       TINYINT      NOT NULL DEFAULT 1,
  usage_count   INT          NOT NULL DEFAULT 0,
  created_by    VARCHAR(64)  DEFAULT NULL,
  created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_domain (domain, enabled),
  KEY idx_usage (usage_count)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='SQL 范例库';

-- -------------------------------------------------------------
-- 8. 会话
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_chat_session (
  id            BIGINT       NOT NULL AUTO_INCREMENT,
  title         VARCHAR(255) DEFAULT NULL COMMENT '首问截断',
  operator_name VARCHAR(64)  NOT NULL,
  message_count INT          NOT NULL DEFAULT 0,
  created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_op (operator_name, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='会话';

-- -------------------------------------------------------------
-- 9. 会话消息（一次问答 = 1 条 USER + 1 条 ASSISTANT）
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_chat_message (
  id               BIGINT        NOT NULL AUTO_INCREMENT,
  session_id       BIGINT        NOT NULL,
  role             VARCHAR(16)   NOT NULL COMMENT 'USER / ASSISTANT',
  operator_name    VARCHAR(64)   DEFAULT NULL,
  question         VARCHAR(2048) DEFAULT NULL COMMENT 'USER 消息的问题原文',
  sql_text         MEDIUMTEXT    DEFAULT NULL,
  explain          TEXT          DEFAULT NULL COMMENT '口径解释',
  assumptions      JSON          DEFAULT NULL COMMENT '模型的假设（JSON 数组）',
  tables_used      JSON          DEFAULT NULL COMMENT '用到的表（JSON 数组）',
  confidence       DECIMAL(3,2)  DEFAULT NULL,
  exec_status      VARCHAR(16)   DEFAULT NULL COMMENT 'OK/ERROR/SKIPPED/UNVERIFIED',
  exec_error       VARCHAR(1024) DEFAULT NULL,
  row_count        BIGINT        DEFAULT NULL,
  columns_json     JSON          DEFAULT NULL COMMENT '结果列名数组',
  rows_preview     JSON          DEFAULT NULL COMMENT '前 10 行二维数组',
  repair_rounds    TINYINT       NOT NULL DEFAULT 0,
  prompt_tokens    INT           DEFAULT NULL,
  completion_tokens INT          DEFAULT NULL,
  elapsed_ms       INT           DEFAULT NULL,
  cost             DECIMAL(10,6) DEFAULT NULL,
  created_at       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_session (session_id, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='会话消息';

-- -------------------------------------------------------------
-- 10. LLM 调用日志（成本核算 + 降级依据）
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_llm_call_log (
  id                BIGINT        NOT NULL AUTO_INCREMENT,
  session_id        BIGINT        DEFAULT NULL,
  message_id        BIGINT        DEFAULT NULL,
  call_type         VARCHAR(16)   DEFAULT NULL COMMENT 'GENERATE/REPAIR/NAMING/ENUM_LABELING/EXAMPLE_DESCRIBE',
  model             VARCHAR(64)   DEFAULT NULL,
  prompt_tokens     INT           DEFAULT NULL,
  completion_tokens INT           DEFAULT NULL,
  total_tokens      INT           DEFAULT NULL,
  cost              DECIMAL(10,6) DEFAULT NULL,
  elapsed_ms        INT           DEFAULT NULL,
  ok                TINYINT       NOT NULL DEFAULT 1,
  error_msg         VARCHAR(512)  DEFAULT NULL,
  created_at        DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_time (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='LLM 调用日志';

-- -------------------------------------------------------------
-- 11. 提示词模板（改提示词不用改代码、不用重启）
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS t_prompt_template (
  id         BIGINT       NOT NULL AUTO_INCREMENT,
  code       VARCHAR(32)  NOT NULL COMMENT 'GENERATE/REPAIR/COLUMN_NAMING/ENUM_LABELING/EXAMPLE_DESCRIBE',
  content    MEDIUMTEXT   NOT NULL,
  remark     VARCHAR(255) DEFAULT NULL,
  updated_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='提示词模板';

-- =============================================================
-- 附：接口 JSON 字段 ↔ 数据库列名 对照（Pydantic alias 依据）
--   execVerifyMode    <- t_app_config.config_value (key=exec_verify_mode)
--   dailyTokenBudget  <- t_app_config.config_value (key=daily_token_budget)
--   llmModel          <- t_app_config.config_value (key=llm_model)
--   llmBaseUrl        <- t_app_config.config_value (key=llm_base_url)
--   sqlTemplate       <- t_template.sql_template   （v1 遗留，本项目不使用）
--   tables / tablesUsed <- t_chat_message.tables_used
--   columns           <- t_chat_message.columns_json
--   rows              <- t_chat_message.rows_preview
-- =============================================================
