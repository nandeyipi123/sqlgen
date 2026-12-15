-- =====================================================================
-- SQLGen 数据迁移校验 SQL（在 mysql 容器里执行）
-- =====================================================================
-- 用法：
--   docker compose -f /opt/sqlgen/docker-compose.yml exec -T mysql \
--     sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" --table' \
--     < /opt/sqlgen/scripts/verify-migration.sql
--
-- 期望值（本地 2026-11-23 实测；ds1=本地示例库，ds2=营销库epmp）：
--   t_table_dict      260 = ds1 9  + ds2 251
--   t_column_dict    6234 = ds1 57 + ds2 6177
--   t_glossary         62 = ds1 17 + ds2 45
--   t_sql_example      70 = ds1 20 + ds2 50
--   t_org_dict        340
--   t_prompt_template   5
--   t_code_dict      2243
--   t_datasource        2（迁移后 jdbc_url 主机必须是 mysql）
--   epmp_mock 251 表 / 6177 字段（无数据，仅结构）
--   demo_marketing 9 表 / 有数据（可选演示库）
--   alembic_version = 0007_column_code_type（或 head）
--   t_chat_message / t_chat_session / t_llm_call_log = 0（甲方要求清空）
-- =====================================================================

SELECT '--- 1. 平台库各表行数 ---' AS section;
SELECT 't_table_dict'      AS tbl, COUNT(*) AS rows_cnt FROM sqlgen.t_table_dict
UNION ALL SELECT 't_column_dict',    COUNT(*) FROM sqlgen.t_column_dict
UNION ALL SELECT 't_column_enum',    COUNT(*) FROM sqlgen.t_column_enum
UNION ALL SELECT 't_code_dict',      COUNT(*) FROM sqlgen.t_code_dict
UNION ALL SELECT 't_glossary',       COUNT(*) FROM sqlgen.t_glossary
UNION ALL SELECT 't_sql_example',    COUNT(*) FROM sqlgen.t_sql_example
UNION ALL SELECT 't_org_dict',       COUNT(*) FROM sqlgen.t_org_dict
UNION ALL SELECT 't_datasource',     COUNT(*) FROM sqlgen.t_datasource
UNION ALL SELECT 't_prompt_template',COUNT(*) FROM sqlgen.t_prompt_template
UNION ALL SELECT 't_app_config',     COUNT(*) FROM sqlgen.t_app_config
UNION ALL SELECT 't_chat_session',   COUNT(*) FROM sqlgen.t_chat_session
UNION ALL SELECT 't_chat_message',   COUNT(*) FROM sqlgen.t_chat_message
UNION ALL SELECT 't_llm_call_log',   COUNT(*) FROM sqlgen.t_llm_call_log;

SELECT '--- 2. 按知识库(ds_id) 拆分 ---' AS section;
SELECT 'table_dict' AS tbl, ds_id, COUNT(*) AS n FROM sqlgen.t_table_dict GROUP BY ds_id
UNION ALL SELECT 'column_dict', ds_id, COUNT(*) FROM sqlgen.t_column_dict GROUP BY ds_id
UNION ALL SELECT 'glossary',    ds_id, COUNT(*) FROM sqlgen.t_glossary   GROUP BY ds_id
UNION ALL SELECT 'sql_example', ds_id, COUNT(*) FROM sqlgen.t_sql_example GROUP BY ds_id
ORDER BY tbl, ds_id;

SELECT '--- 3. 结构库 epmp_mock（只校验结构，无数据） ---' AS section;
SELECT 'epmp_mock.tables' AS k, COUNT(*) AS v
  FROM information_schema.tables
 WHERE table_schema='epmp_mock' AND table_type='BASE TABLE'
UNION ALL
SELECT 'epmp_mock.columns', COUNT(*)
  FROM information_schema.columns
 WHERE table_schema='epmp_mock';

SELECT '--- 4. 演示库 demo_marketing（可选） ---' AS section;
SELECT 'demo_marketing.tables' AS k, COUNT(*) AS v
  FROM information_schema.tables
 WHERE table_schema='demo_marketing'
UNION ALL
SELECT 'demo_marketing.c_khxx_rows', COUNT(*) FROM demo_marketing.c_khxx;

SELECT '--- 5. 数据源（jdbc_url 主机必须是 mysql:3306；密码字段为密文/明文不打印） ---' AS section;
SELECT id, name, db_schema, is_default, enabled, exec_verify_mode, jdbc_url
  FROM sqlgen.t_datasource;

SELECT '--- 6. 试跑档位/模型等关键配置 ---' AS section;
SELECT config_key, CASE WHEN config_key IN ('login_password','admin_password')
                         THEN CONCAT(LEFT(config_value, 12), '...(bcrypt)')
                         ELSE config_value END AS config_value
  FROM sqlgen.t_app_config
 ORDER BY config_key;

SELECT '--- 7. Alembic 版本 ---' AS section;
SELECT version_num FROM sqlgen.alembic_version;

SELECT '--- 8. 字符集检查（必须 utf8mb4） ---' AS section;
SELECT SCHEMA_NAME, DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME
  FROM information_schema.SCHEMATA
 WHERE SCHEMA_NAME IN ('sqlgen','epmp_mock','demo_marketing');

SELECT '--- 9. 聊天记录/日志应为 0（甲方选「清空聊天记录」） ---' AS section;
SELECT (SELECT COUNT(*) FROM sqlgen.t_chat_message) AS chat_message,
       (SELECT COUNT(*) FROM sqlgen.t_chat_session) AS chat_session,
       (SELECT COUNT(*) FROM sqlgen.t_llm_call_log) AS llm_call_log;
