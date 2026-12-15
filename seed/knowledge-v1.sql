-- =============================================================
-- 知识库种子数据 v1（由 scripts/gen-knowledge.py 自动生成）
-- 注意：字段/类型/枚举值来自真实库，中文名与口径为人工整理
-- 依赖：docs/08-数据库DDL.sql 已执行
-- =============================================================
SET NAMES utf8mb4;
USE sqlgen;

-- 幂等：先清空再灌（1 = 本地示例库数据源 id）
DELETE FROM t_column_enum WHERE ds_id = 1;
DELETE FROM t_column_dict WHERE ds_id = 1;
DELETE FROM t_table_dict  WHERE ds_id = 1;
DELETE FROM t_glossary;
DELETE FROM t_sql_example;

-- 1) 数据源
INSERT INTO t_datasource (id, name, db_type, jdbc_url, username, password_enc, db_schema, read_only_checked, is_default) VALUES (1, '本地示例库', 'mysql', 'mysql+pymysql://sqlgen_ro:sqlgen_ro_2026@127.0.0.1:3306/demo_marketing?charset=utf8mb4', 'sqlgen_ro', 'sqlgen_ro_2026', 'demo_marketing', 1, 1) ON DUPLICATE KEY UPDATE db_schema = VALUES(db_schema);

-- 2) 表字典
INSERT INTO t_table_dict (ds_id, table_name, table_comment, business_name, column_count, is_common) VALUES (1, 'c_khxx', NULL, '客户基本信息表', 9, 1);
INSERT INTO t_table_dict (ds_id, table_name, table_comment, business_name, column_count, is_common) VALUES (1, 'c_yhxx', NULL, '用户信息表', 7, 1);
INSERT INTO t_table_dict (ds_id, table_name, table_comment, business_name, column_count, is_common) VALUES (1, 'c_jld', NULL, '计量点信息表', 5, 0);
INSERT INTO t_table_dict (ds_id, table_name, table_comment, business_name, column_count, is_common) VALUES (1, 'c_bdzz', NULL, '表计装置信息表', 6, 0);
INSERT INTO t_table_dict (ds_id, table_name, table_comment, business_name, column_count, is_common) VALUES (1, 'c_dlsb', NULL, '电能表信息表', 6, 0);
INSERT INTO t_table_dict (ds_id, table_name, table_comment, business_name, column_count, is_common) VALUES (1, 'c_ysdf', NULL, '应收电费表', 8, 1);
INSERT INTO t_table_dict (ds_id, table_name, table_comment, business_name, column_count, is_common) VALUES (1, 'c_ydl', NULL, '用电量月表', 5, 1);
INSERT INTO t_table_dict (ds_id, table_name, table_comment, business_name, column_count, is_common) VALUES (1, 'c_tq', NULL, '台区信息表', 5, 0);
INSERT INTO t_table_dict (ds_id, table_name, table_comment, business_name, column_count, is_common) VALUES (1, 'c_tqxs', NULL, '台区线损月表', 6, 0);

-- 3) 字段字典
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_khxx', 'khbh', 'varchar(32)', '客户编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_khxx', 'khmc', 'varchar(128)', '客户名称', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_khxx', 'gds', 'varchar(8)', '供电所代码', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_khxx', 'yhlx', 'varchar(4)', '用户类型', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_khxx', 'khzt', 'varchar(4)', '客户状态', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_khxx', 'lxdh', 'varchar(32)', '联系电话', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_khxx', 'dz', 'varchar(255)', '客户地址', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_khxx', 'lrrq', 'date', '立户日期', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_khxx', 'bz', 'varchar(255)', '备注', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_yhxx', 'yhbh', 'varchar(32)', '用户编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_yhxx', 'khbh', 'varchar(32)', '客户编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_yhxx', 'yhmc', 'varchar(128)', '用户名称', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_yhxx', 'yhzt', 'varchar(4)', '用户状态', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_yhxx', 'bdrq', 'date', '报装日期', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_yhxx', 'tqbh', 'varchar(32)', '台区编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_yhxx', 'dz', 'varchar(255)', '用电地址', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_jld', 'jldbh', 'varchar(32)', '计量点编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_jld', 'yhbh', 'varchar(32)', '用户编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_jld', 'bdzzh', 'varchar(32)', '表计装置编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_jld', 'jldzt', 'varchar(4)', '计量点状态', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_jld', 'jldlx', 'varchar(4)', '计量点类型', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_bdzz', 'bdzzh', 'varchar(32)', NULL, '表计装置编号', 0, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_bdzz', 'jldbh', 'varchar(32)', NULL, '计量点编号', 0, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_bdzz', 'sbxh', 'varchar(64)', NULL, '设备型号', 0, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_bdzz', 'anzrq', 'date', NULL, '安装日期', 0, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_bdzz', 'bzzt', 'varchar(4)', NULL, '装置状态', 0, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_bdzz', 'bz', 'varchar(255)', NULL, '备注', 0, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_dlsb', 'dbbh', 'varchar(32)', '电能表编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_dlsb', 'bdzzh', 'varchar(32)', '表计装置编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_dlsb', 'bl', 'int', '倍率', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_dlsb', 'zzcs', 'int', '装置常数', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_dlsb', 'jjrq', 'date', '检定日期', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_dlsb', 'zt', 'varchar(4)', '电能表状态', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ysdf', 'id', 'bigint', '主键', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ysdf', 'khbh', 'varchar(32)', '客户编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ysdf', 'yhbh', 'varchar(32)', '用户编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ysdf', 'ym', 'varchar(6)', '账期', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ysdf', 'ysje', 'decimal(16,2)', '应收金额', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ysdf', 'sjje', 'decimal(16,2)', '实收金额', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ysdf', 'qfje', 'decimal(16,2)', '欠费金额', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ysdf', 'yjje', 'decimal(16,2)', '违约金', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ydl', 'id', 'bigint', '主键', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ydl', 'yhbh', 'varchar(32)', '用户编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ydl', 'ym', 'varchar(6)', '账期', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ydl', 'ydl', 'decimal(16,2)', '用电量', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_ydl', 'dj', 'decimal(10,4)', '电价', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tq', 'tqbh', 'varchar(32)', '台区编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tq', 'tqmc', 'varchar(128)', '台区名称', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tq', 'gds', 'varchar(8)', '供电所代码', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tq', 'tqrl', 'decimal(16,2)', '台区容量', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tq', 'tqzt', 'varchar(4)', '台区状态', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tqxs', 'id', 'bigint', '主键', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tqxs', 'tqbh', 'varchar(32)', '台区编号', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tqxs', 'ym', 'varchar(6)', '账期', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tqxs', 'gdl', 'decimal(16,2)', '供电量', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tqxs', 'sdl', 'decimal(16,2)', '售电量', NULL, 1, 0);
INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, business_name, ai_suggest, review_status, is_enum) VALUES (1, 'c_tqxs', 'xsdl', 'decimal(16,2)', '线损电量', NULL, 1, 0);
UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = 'c_khxx' AND column_name = 'gds';
UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = 'c_khxx' AND column_name = 'yhlx';
UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = 'c_khxx' AND column_name = 'khzt';
UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = 'c_yhxx' AND column_name = 'yhzt';
UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = 'c_jld' AND column_name = 'jldzt';
UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = 'c_jld' AND column_name = 'jldlx';
UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = 'c_bdzz' AND column_name = 'bzzt';
UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = 'c_dlsb' AND column_name = 'zt';
UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = 'c_tq' AND column_name = 'gds';
UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = 'c_tq' AND column_name = 'tqzt';

-- 4) 枚举值字典
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'gds', 'YC', '城东供电所', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'gds', 'CN', '城南供电所', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'gds', 'XC', '新城供电所', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'gds', 'BH', '滨海供电所', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'gds', 'LA', '临安供电所', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'yhlx', '01', '居民', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'yhlx', '02', '商业', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'yhlx', '03', '大工业', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'yhlx', '04', '一般工商业', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'yhlx', '05', '农业生产', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'khzt', '01', '正常', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'khzt', '02', '暂停', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_khxx', 'khzt', '03', '销户', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_yhxx', 'yhzt', '01', '正常', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_yhxx', 'yhzt', '02', '暂停', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_yhxx', 'yhzt', '03', '销户', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_jld', 'jldzt', '01', '正常', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_jld', 'jldzt', '02', '停用', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_jld', 'jldlx', '01', '单相计量点', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_jld', 'jldlx', '02', '三相计量点', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_bdzz', 'bzzt', '01', '正常', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_dlsb', 'zt', '01', '正常', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_tq', 'gds', 'YC', '城东供电所', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_tq', 'gds', 'CN', '城南供电所', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_tq', 'gds', 'XC', '新城供电所', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_tq', 'gds', 'BH', '滨海供电所', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_tq', 'gds', 'LA', '临安供电所', 'MANUAL', 1);
INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, label_source, review_status) VALUES (1, 'c_tq', 'tqzt', '01', '正常', 'MANUAL', 1);

-- 5) 业务口径字典
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('欠费', '欠缴,欠费金额,欠电费', '客户尚未缴纳的电费金额', 'c_ysdf.qfje > 0', 'c_ysdf', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('应收电费', '应收金额,应收', '按账期应收取的电费金额', 'SUM(c_ysdf.ysje)', 'c_ysdf', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('实收电费', '实收金额,已收电费,实收', '实际已经收回的电费金额', 'SUM(c_ysdf.sjje)', 'c_ysdf', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('违约金', '滞纳金,违约', '客户逾期未缴电费产生的违约费用', 'c_ysdf.yjje', 'c_ysdf', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('电费回收率', '回收率', '实收电费占应收电费的比例', 'ROUND(SUM(c_ysdf.sjje)/SUM(c_ysdf.ysje)*100,2)', 'c_ysdf', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('专变用户', '专用变压器用户,专变', '专用变压器供电的用户，一般为大工业及一般工商业用户', 'c_khxx.yhlx IN (''03'',''04'')', 'c_khxx', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('台区线损率', '线损率,线损', '台区供电量与售电量之差占供电量的比例', 'ROUND((c_tqxs.gdl - c_tqxs.sdl)/c_tqxs.gdl*100,2)', 'c_tqxs', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('供电量', '台区供电量', '台区总供电电量', 'c_tqxs.gdl', 'c_tqxs', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('售电量', '台区售电量', '台区实际售出的电量', 'c_tqxs.sdl', 'c_tqxs', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('销户', '已销户,注销', '客户或用户状态为销户', 'c_yhxx.yhzt = ''03''', 'c_yhxx', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('客户数', '客户数量,客户总数,多少客户', '在册的有效客户数量，只统计状态正常的客户（khzt=''01''），不含暂停和销户。若用户明确要含全部状态，再用 khzt IN (''01'',''02'',''03'')', 'c_khxx.khzt = ''01''', 'c_khxx', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('欠费率', '欠费比例', '欠费金额占应收电费的比例（金额口径，不是户数口径）。注意 qfje 可能有冲正负值，如需剔除负值用 GREATEST(c_ysdf.qfje,0)', 'ROUND(SUM(c_ysdf.qfje)/SUM(c_ysdf.ysje)*100,2)', 'c_ysdf', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('欠费用户占比', '欠费户数占比,欠费户数比例', '存在欠费的用户数占总用户数的比例（户数口径，与「欠费率」的金额口径区分）', 'ROUND(COUNT(DISTINCT CASE WHEN c_ysdf.qfje>0 THEN c_ysdf.yhbh END)/COUNT(DISTINCT c_ysdf.yhbh)*100,2)', 'c_ysdf', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('供电所归属', '供电所属地,按供电所统计', '设备类对象（计量点/表计装置/电能表/台区/线损）的供电所归属以台区 c_tq.gds 为准；客户与电费类以 c_khxx.gds 为准。两者在跨供电所台区时结果会不同', '设备类 JOIN c_yhxx ON tqbh 后取 c_tq.gds；客户类直接 c_khxx.gds', 'c_tq,c_khxx', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('账期', '月份,年月,ym', '电费账期，格式为 6 位字符串 yyyyMM（如 2026 年 10 月写作 ''202610''）。「上个月」指当前月份的上一月', 'c_ysdf.ym = ''202610''', 'c_ysdf,c_ydl,c_tqxs', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('环比', '月度环比,环比变化', '本月指标相对上月的增减幅度：(本月-上月)/上月*100，下降为负值', 'ROUND((本月值-上月值)/上月值*100,2)', 'c_ydl,c_ysdf', 1);
INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) VALUES ('平均电价', '均价,电价水平', '应收电费合计除以用电量合计，单位为元/千瓦时', 'ROUND(SUM(c_ysdf.ysje)/SUM(c_ydl.ydl),4)', 'c_ysdf,c_ydl', 1);

-- 6) SQL 范例库（few-shot 语料）
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('上个月城东供电所的欠费客户清单', 'SELECT a.khbh AS 客户编号, a.khmc AS 客户名称, a.gds AS 供电所, b.ym AS 账期, b.qfje AS 欠费金额 FROM c_khxx a JOIN c_ysdf b ON a.khbh = b.khbh WHERE b.ym = ''202610'' AND a.gds = ''YC'' AND b.qfje > 0 ORDER BY b.qfje DESC', '电费', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年10月各供电所的欠费总额', 'SELECT a.gds AS 供电所, SUM(b.qfje) AS 欠费总额 FROM c_khxx a JOIN c_ysdf b ON a.khbh = b.khbh WHERE b.ym = ''202610'' GROUP BY a.gds ORDER BY 欠费总额 DESC', '电费', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年10月各供电所的电费回收率', 'SELECT a.gds AS 供电所, SUM(b.ysje) AS 应收电费, SUM(b.sjje) AS 实收电费, ROUND(SUM(b.sjje) / SUM(b.ysje) * 100, 2) AS 回收率 FROM c_khxx a JOIN c_ysdf b ON a.khbh = b.khbh WHERE b.ym = ''202610'' GROUP BY a.gds', '电费', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年10月各台区的线损率', 'SELECT b.tqmc AS 台区名称, b.gds AS 供电所, ROUND((a.gdl - a.sdl) / a.gdl * 100, 2) AS 线损率 FROM c_tqxs a JOIN c_tq b ON a.tqbh = b.tqbh WHERE a.ym = ''202610'' ORDER BY 线损率 DESC', '台区', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年10月大工业用户的用电量明细', 'SELECT k.khbh AS 客户编号, k.khmc AS 客户名称, d.ym AS 账期, d.ydl AS 用电量 FROM c_khxx k JOIN c_yhxx y ON k.khbh = y.khbh JOIN c_ydl d ON y.yhbh = d.yhbh WHERE k.yhlx = ''03'' AND d.ym = ''202610''', '电量', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('各用户类型的客户数量分布', 'SELECT yhlx AS 用户类型, COUNT(*) AS 客户数量 FROM c_khxx GROUP BY yhlx ORDER BY 客户数量 DESC', '客户档案', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('台区容量大于400的台区清单', 'SELECT tqbh AS 台区编号, tqmc AS 台区名称, gds AS 供电所, tqrl AS 台区容量 FROM c_tq WHERE tqrl > 400 ORDER BY tqrl DESC', '台区', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年10月违约金总额', 'SELECT SUM(yjje) AS 违约金总额 FROM c_ysdf WHERE ym = ''202610''', '电费', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('安装了电能表的计量点清单', 'SELECT j.jldbh AS 计量点编号, j.yhbh AS 用户编号, b.bdzzh AS 表计装置编号, d.dbbh AS 电能表编号 FROM c_jld j JOIN c_bdzz b ON j.bdzzh = b.bdzzh JOIN c_dlsb d ON b.bdzzh = d.bdzzh', '计量', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年10月用电量最大的前10个用户', 'SELECT yhbh AS 用户编号, ydl AS 用电量 FROM c_ydl WHERE ym = ''202610'' ORDER BY ydl DESC LIMIT 10', '电量', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('居民类型的客户有多少', 'SELECT COUNT(*) AS 居民客户数 FROM c_khxx WHERE yhlx = ''01''', '客户档案', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('客户名称里包含化工的客户有哪些', 'SELECT khbh AS 客户编号, khmc AS 客户名称, gds AS 供电所 FROM c_khxx WHERE khmc LIKE ''%化工%''', '客户档案', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('城南供电所各台区2026年10月的售电量', 'SELECT t.tqmc AS 台区名称, x.sdl AS 售电量 FROM c_tqxs x JOIN c_tq t ON x.tqbh = t.tqbh WHERE x.ym = ''202610'' AND t.gds = ''CN'' ORDER BY 售电量 DESC', '台区', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年10月各用户类型的用电量合计', 'SELECT k.yhlx AS 用户类型, SUM(d.ydl) AS 用电量合计 FROM c_khxx k JOIN c_yhxx y ON k.khbh = y.khbh JOIN c_ydl d ON y.yhbh = d.yhbh WHERE d.ym = ''202610'' GROUP BY k.yhlx', '电量', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年10月有欠费的用户数量按供电所统计', 'SELECT a.gds AS 供电所, COUNT(DISTINCT a.khbh) AS 欠费客户数 FROM c_khxx a JOIN c_ysdf b ON a.khbh = b.khbh WHERE b.ym = ''202610'' AND b.qfje > 0 GROUP BY a.gds', '电费', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年10月应收电费总额是多少', 'SELECT SUM(ysje) AS 应收电费总额 FROM c_ysdf WHERE ym = ''202610''', '电费', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年9月所有台区的售电量合计', 'SELECT SUM(sdl) AS 售电量合计 FROM c_tqxs WHERE ym = ''202609''', '台区', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('正常状态的客户有多少个', 'SELECT COUNT(*) AS 正常客户数 FROM c_khxx WHERE khzt = ''01''', '客户档案', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('各台区的用户数量', 'SELECT t.tqmc AS 台区名称, COUNT(y.yhbh) AS 用户数 FROM c_yhxx y JOIN c_tq t ON y.tqbh = t.tqbh GROUP BY t.tqmc ORDER BY 用户数 DESC', '台区', 'IMPORT', 0, 1, 0);
INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) VALUES ('2026年10月既欠费又用电量超过10000的用户清单，显示所属台区名称', 'SELECT k.khbh AS 客户编号, k.khmc AS 客户名称, t.tqmc AS 台区名称, d.ydl AS 用电量, f.qfje AS 欠费金额 FROM c_khxx k JOIN c_yhxx y ON k.khbh = y.khbh JOIN c_tq t ON y.tqbh = t.tqbh JOIN c_ydl d ON y.yhbh = d.yhbh JOIN c_ysdf f ON y.yhbh = f.yhbh AND f.ym = d.ym WHERE d.ym = ''202610'' AND d.ydl > 10000 AND f.qfje > 0', '电费', 'IMPORT', 0, 1, 0);

SELECT '知识点导入完成' AS msg;