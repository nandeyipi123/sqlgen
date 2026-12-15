# M7 · DDL 变更（多知识库）

> 供 Lead 合并进 `docs/08-数据库DDL.sql`。已由 Alembic 迁移 `0003_multi_kb` 在现有库执行成功。
> 设计依据：`docs/17-多知识库设计.md` §3.2。

- 迁移文件：`server/alembic/versions/0003_multi_kb.py`
- 当前版本：`alembic current` → `0003_multi_kb (head)`
- 影响：**只加表/列，不删不改已有字段**；现有 ds_id=1 的 demo 数据保持完好

---

## 1. 新增表：`t_code_dict`（代码字典 / 权威枚举）

```sql
CREATE TABLE t_code_dict (
  id           BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  ds_id        BIGINT       NOT NULL COMMENT '数据源/知识库 id',
  code_type    VARCHAR(64)  NOT NULL COMMENT '代码分类，如 elecTypeCode',
  code_value   VARCHAR(64)  NOT NULL COMMENT '代码值，如 905',
  code_name    VARCHAR(255) NOT NULL COMMENT '代码名称，如 政策性交叉补贴',
  parent_value VARCHAR(64)  DEFAULT NULL COMMENT '上级代码（多级代码）',
  source       VARCHAR(16)  NOT NULL DEFAULT 'SYNC' COMMENT 'SYNC/DDL/MANUAL',
  review_status TINYINT     NOT NULL DEFAULT 1 COMMENT '1通过 0待审',
  sync_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '同步时间',
  PRIMARY KEY (id),
  UNIQUE KEY uk_ds_type_value (ds_id, code_type, code_value),
  KEY idx_type (ds_id, code_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='代码字典（权威枚举）';
```

用途：有中央代码表的库（epmp `m_p_code`）直接同步，作为**权威枚举**；
没有代码表的库继续用 `t_column_enum`（采样 + AI + 人工审核）。两套并存，不冲突。

## 2. 修改已有表

```sql
-- ② 表字典：表池状态 + 来源
ALTER TABLE t_table_dict
  ADD COLUMN pool_status TINYINT NOT NULL DEFAULT 0
    COMMENT '0未纳入 1核心表(注入prompt) 2关注(可见不注入)',
  ADD COLUMN source VARCHAR(16) NOT NULL DEFAULT 'SYNC'
    COMMENT 'SYNC连库/DDL导入/SQL反推';

-- ③ 字段字典：来源 + 生成列/废弃列标记
ALTER TABLE t_column_dict
  ADD COLUMN source VARCHAR(16) NOT NULL DEFAULT 'SYNC'
    COMMENT 'SYNC连库/DDL导入/SQL反推',
  ADD COLUMN is_generated TINYINT NOT NULL DEFAULT 0
    COMMENT '生成列，不可用于 WHERE/INSERT',
  ADD COLUMN is_deprecated TINYINT NOT NULL DEFAULT 0
    COMMENT '注释标注已废弃';

-- ④ 口径字典：ds_id 可空（NULL = 全局口径，跨库通用）
ALTER TABLE t_glossary
  ADD COLUMN ds_id BIGINT DEFAULT NULL
    COMMENT 'NULL=全局口径（跨库通用）';

-- ⑤ 范例库 / 会话：绑定知识库（已有行默认归 ds_id=1）
ALTER TABLE t_sql_example
  ADD COLUMN ds_id BIGINT NOT NULL DEFAULT 1 COMMENT '所属知识库';
ALTER TABLE t_chat_session
  ADD COLUMN ds_id BIGINT NOT NULL DEFAULT 1 COMMENT '会话绑定的知识库';

-- ⑥ 数据源：展示名 / 排序 / 启用
ALTER TABLE t_datasource
  ADD COLUMN display_name VARCHAR(64) COMMENT '界面显示名，如 营销库',
  ADD COLUMN sort_no INT NOT NULL DEFAULT 0 COMMENT '排序号',
  ADD COLUMN enabled TINYINT NOT NULL DEFAULT 1 COMMENT '是否启用';
ALTER TABLE t_datasource
  ADD INDEX idx_enabled_sort (enabled, sort_no);
```

## 3. 数据回填（关键，别漏）

```sql
-- 现有 demo 库 9 张表默认纳入核心表池，否则改成按 ds 加载后会突然查不到表
UPDATE t_table_dict SET pool_status = 1 WHERE pool_status = 0;

-- 数据源展示名先沿用 name
UPDATE t_datasource SET display_name = name WHERE display_name IS NULL;
```

## 4. 注意事项

1. `t_glossary.term` 目前仍是**全局唯一**（一期约束未改）。库专属口径（`ds_id` 非空）与全局口径**不能同名**：需要同名时，请让库专属术语使用不同名称，或后续把唯一键改为 `(term, ds_id)`（需另开迁移，M7 本轮不改）。
2. `ds_id` 没有建外键（与现有表风格一致），删除数据源不级联删知识；字典数据保留，避免误删。
3. `pool_status` 默认 0 是"未纳入"，但**连库同步（sync_dictionary）新插入的表会显式写 1**；数据迁移 agent 若用 SQL 直接 INSERT，请显式带 `pool_status=1`，否则 epmp 知识库不会被注入 prompt。
