-- =============================================================
-- epmp 字段 → code_type 映射修正（M4，ds_id=2，幂等）
-- 由 server/app/tools/migrate_field_codes.py 从真实 SQL 的 m_p_code join 自动生成
-- 生成时间：2026-11-13 09:21:37
--
-- 前置：后端 M14 已给 t_column_dict 加 code_type / code_type_source 两列；
--       0004_glossary_scope 已执行；M2/M3 知识库已导入（ds_id=2）
-- 安全：只 UPDATE ds_id=2；语句幂等（重复执行结果一致）；不触碰 ds_id=1
-- 来源说明：code_type_source='SQL' = SQL join 直接证据；
--                  'SQL_NAME' = 同名列在 SQL 里唯一映射的推断；
--                  'SQL_ENABLE' = SQL 证据表明是枚举、同时补开 is_enum=1
-- =============================================================
SET NAMES utf8mb4;
START TRANSACTION;

-- -------------------------------------------------------------
-- A. SQL join 直接证据：74 个字段（HIGH/MEDIUM；其中 7 个同时补开 is_enum，见 §C）
-- -------------------------------------------------------------
UPDATE `t_column_dict` SET `code_type` = 'settleFlag', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_a_fs_pay_info' AND `column_name` = 'settle_flag';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'noteTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_a_inv_ver' AND `column_name` = 'note_type_code';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'noteTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_a_note_info' AND `column_name` = 'note_type_code';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'payMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_a_pay_flow' AND `column_name` = 'pay_mode';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'settleMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_a_pay_flow' AND `column_name` = 'settle_mode';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'chargeType', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_a_pay_flow' AND `column_name` = 'type_code';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'certType', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cert' AND `column_name` = 'cert_type_code';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'custSortCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'cons_sort_code';  -- 证据 5 次
UPDATE `t_column_dict` SET `code_type` = 'ctlMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'ctl_mode';  -- 证据 5 次
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'elec_type_code';  -- 证据 13 次
UPDATE `t_column_dict` SET `code_type` = 'noteTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'note_type_code';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'ruralConsCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'rural_cons_code';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'statusCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'status_code';  -- 证据 11 次
UPDATE `t_column_dict` SET `code_type` = 'tradeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'trade_code';  -- 证据 5 次
UPDATE `t_column_dict` SET `code_type` = 'psVoltCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'volt_code';  -- 证据 7 次
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'elec_type_code';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'fe_flag';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'pfStdCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'pf_std_code';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'tradeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'trade_code';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'ts_flag';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'baCalcMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc_tactic' AND `column_name` = 'ba_calc_mode';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'pfEvalMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc_tactic' AND `column_name` = 'pf_eval_mode';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'prcTacticType', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc_tactic' AND `column_name` = 'type_code';  -- 证据 5 次
UPDATE `t_column_dict` SET `code_type` = 'absoMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'abso_mode';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'gcTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'elec_gener_type';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'gcSortCodeType', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'gc_sort_code';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'gcType', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'gc_type';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'gcStatusCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'status_code';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'tradeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'trade_code';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'psVoltCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'volt_code';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'endTimeType', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism' AND `column_name` = 'end_time_type';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'startTimeType', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism' AND `column_name` = 'start_time_type';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_meter' AND `column_name` = 'ref_meter_flag';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'wiringMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_meter' AND `column_name` = 'wiring_mode';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'readTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_meter_read' AND `column_name` = 'read_type_code';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'calcMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'calc_mode';  -- 证据 6 次
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'll_bill_flag';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'llCalcMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'll_calc_mode';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'll_share_flag';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'measMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'meas_mode';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'mpAttrCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'mp_attr_code';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'mpStatus', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'status_code';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'tl_bill_flag';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'tl_share_flag';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'mpSortCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'type_code';  -- 证据 5 次
UPDATE `t_column_dict` SET `code_type` = 'usageTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'usage_type_code';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'cpuType', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'cpu_type';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'meterStatus', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'cur_status_code';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'meterTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'type_code';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_prc_amt_arc' AND `column_name` = 'elec_type_code';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'custSortCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'cons_sort_code';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'ctlMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'ctl_mode';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'ruralConsCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'rural_cons_code';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'tradeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'trade_type_code';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'psVoltCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'volt_code';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'absoMode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'abso_mode';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'prcTsCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_kwh_amt_arc' AND `column_name` = 'prc_ts_code';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'chkunitSort', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_g_chkunit' AND `column_name` = 'chkunit_type_code';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'psVoltCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_g_line' AND `column_name` = 'volt_code';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'pubPrivFlag', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_g_tg' AND `column_name` = 'pub_priv_flag';  -- 证据 4 次
UPDATE `t_column_dict` SET `code_type` = 'runStatusCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_g_tran' AND `column_name` = 'run_status_code';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'tlAlgCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_g_tran' AND `column_name` = 'ts_alg_flag';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'mrModeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'actual_mode';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'mrStatusCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'mr_status_code';  -- 证据 2 次
UPDATE `t_column_dict` SET `code_type` = 'readTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'read_type_code';  -- 证据 3 次
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_rt_time_sharing_statistics' AND `column_name` = 'elec_type_code';  -- 证据 1 次
UPDATE `t_column_dict` SET `code_type` = 'prcVoltCode', `code_type_source` = 'SQL' WHERE `ds_id` = 2 AND `table_name` = 'm_rt_time_sharing_statistics' AND `column_name` = 'volt_code';  -- 证据 1 次

-- -------------------------------------------------------------
-- B. 同名列唯一映射推断：67 个字段（code_type_source='SQL_NAME'）
--    只在该列名在全部 SQL 证据里唯一对应一个 code_type 时推断，避免 status_code/type_code 这类多义列
-- -------------------------------------------------------------
UPDATE `t_column_dict` SET `code_type` = 'noteTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_inv' AND `column_name` = 'note_type_code';  -- 由同名列推断（6 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ctlMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_pay_flow' AND `column_name` = 'ctl_mode';  -- 由同名列推断（6 次证据）
UPDATE `t_column_dict` SET `code_type` = 'settleMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_pc_tran' AND `column_name` = 'settle_mode';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'custSortCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow' AND `column_name` = 'cons_sort_code';  -- 由同名列推断（7 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ctlMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow' AND `column_name` = 'ctl_mode';  -- 由同名列推断（6 次证据）
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow' AND `column_name` = 'elec_type_code';  -- 由同名列推断（22 次证据）
UPDATE `t_column_dict` SET `code_type` = 'payMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow' AND `column_name` = 'pay_mode';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'settleFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow' AND `column_name` = 'settle_flag';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'custSortCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'cons_sort_code';  -- 由同名列推断（7 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ctlMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'ctl_mode';  -- 由同名列推断（6 次证据）
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'elec_type_code';  -- 由同名列推断（22 次证据）
UPDATE `t_column_dict` SET `code_type` = 'payMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'pay_mode';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'settleFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'settle_flag';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'settleFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcved_flow' AND `column_name` = 'settle_flag';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'settleFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'settle_flag';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'settleMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'settle_mode';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'elec_type_code';  -- 由同名列推断（22 次证据）
UPDATE `t_column_dict` SET `code_type` = 'settleFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'settle_flag';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'wiringMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'wiring_mode';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp_info' AND `column_name` = 'ts_flag';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'meterStatus', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_d_lc_equip' AND `column_name` = 'cur_status_code';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'wiringMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_d_lc_equip' AND `column_name` = 'wiring_mode';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'wiringMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'wiring_mode';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'prcTsCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_base_amt_arc' AND `column_name` = 'prc_ts_code';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_cat_prc' AND `column_name` = 'elec_type_code';  -- 由同名列推断（22 次证据）
UPDATE `t_column_dict` SET `code_type` = 'tradeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_prc_amt_arc' AND `column_name` = 'trade_type_code';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'elec_type_code';  -- 由同名列推断（22 次证据）
UPDATE `t_column_dict` SET `code_type` = 'noteTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'note_type_code';  -- 由同名列推断（6 次证据）
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_snap_arc' AND `column_name` = 'elec_type_code';  -- 由同名列推断（22 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_snap_arc' AND `column_name` = 'fe_flag';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'pfStdCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_snap_arc' AND `column_name` = 'pf_std_code';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'tradeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_snap_arc' AND `column_name` = 'trade_type_code';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_snap_arc' AND `column_name` = 'ts_flag';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'baCalcMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_tactic_snap_arc' AND `column_name` = 'ba_calc_mode';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'pfEvalMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_tactic_snap_arc' AND `column_name` = 'pf_eval_mode';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'runStatusCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_tactic_snap_arc' AND `column_name` = 'run_status_code';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'prcTsCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_fc_mp_pq_det_arc' AND `column_name` = 'prc_ts_code';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'gcSortCodeType', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'gc_sort_code';  -- 由同名列推断（2 次证据）
UPDATE `t_column_dict` SET `code_type` = 'tradeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'trade_type_code';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'll_bill_flag';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'll_share_flag';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'measMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'meas_mode';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'tl_bill_flag';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'tl_share_flag';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'ts_flag';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'usageTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'usage_type_code';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'prcTsCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_pq_arc' AND `column_name` = 'prc_ts_code';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'prcTsCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_pf_amt_arc' AND `column_name` = 'prc_ts_code';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'prcTsCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_e_pl_amt_arc' AND `column_name` = 'prc_ts_code';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'llCalcMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_g_line' AND `column_name` = 'll_calc_mode';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'runStatusCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_g_line' AND `column_name` = 'run_status_code';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'runStatusCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_g_tg' AND `column_name` = 'run_status_code';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ruralConsCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_g_tg' AND `column_name` = 'rural_cons_code';  -- 由同名列推断（2 次证据）
UPDATE `t_column_dict` SET `code_type` = 'pubPrivFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_g_tran' AND `column_name` = 'pub_priv_flag';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ynJudgeFlag', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'ref_meter_flag';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'usageTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_r_plan_arc' AND `column_name` = 'usage_type_code';  -- 由同名列推断（3 次证据）
UPDATE `t_column_dict` SET `code_type` = 'wiringMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_r_tmnl_run' AND `column_name` = 'wiring_mode';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'absoMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'abso_mode';  -- 由同名列推断（4 次证据）
UPDATE `t_column_dict` SET `code_type` = 'custSortCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'cons_sort_code';  -- 由同名列推断（7 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ctlMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'ctl_mode';  -- 由同名列推断（6 次证据）
UPDATE `t_column_dict` SET `code_type` = 'gcTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'elec_gener_type';  -- 由同名列推断（2 次证据）
UPDATE `t_column_dict` SET `code_type` = 'elecTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'elec_type_code';  -- 由同名列推断（22 次证据）
UPDATE `t_column_dict` SET `code_type` = 'gcType', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'gc_type';  -- 由同名列推断（2 次证据）
UPDATE `t_column_dict` SET `code_type` = 'noteTypeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'note_type_code';  -- 由同名列推断（6 次证据）
UPDATE `t_column_dict` SET `code_type` = 'ruralConsCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'rural_cons_code';  -- 由同名列推断（2 次证据）
UPDATE `t_column_dict` SET `code_type` = 'settleMode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'settle_mode';  -- 由同名列推断（1 次证据）
UPDATE `t_column_dict` SET `code_type` = 'tradeCode', `code_type_source` = 'SQL_NAME' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'trade_code';  -- 由同名列推断（11 次证据）

-- -------------------------------------------------------------
-- C. SQL 证据表明是枚举、但当前 is_enum=0：7 个字段（同时补开 is_enum=1）
-- -------------------------------------------------------------
UPDATE `t_column_dict` SET `is_enum` = 1, `code_type` = 'noteUseState', `code_type_source` = 'SQL_ENABLE' WHERE `ds_id` = 2 AND `table_name` = 'm_a_inv' AND `column_name` = 'note_use_state';
UPDATE `t_column_dict` SET `is_enum` = 1, `code_type` = 'ownerClassify', `code_type_source` = 'SQL_ENABLE' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'owner_classify';
UPDATE `t_column_dict` SET `is_enum` = 1, `code_type` = 'proSort', `code_type_source` = 'SQL_ENABLE' WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism' AND `column_name` = 'pro_sort';
UPDATE `t_column_dict` SET `is_enum` = 1, `code_type` = 'meterModelNo', `code_type_source` = 'SQL_ENABLE' WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'model_code';
UPDATE `t_column_dict` SET `is_enum` = 1, `code_type` = 'mrSectAttr', `code_type_source` = 'SQL_ENABLE' WHERE `ds_id` = 2 AND `table_name` = 'm_r_sect' AND `column_name` = 'attr';
UPDATE `t_column_dict` SET `is_enum` = 1, `code_type` = 'elePriceModel', `code_type_source` = 'SQL_ENABLE' WHERE `ds_id` = 2 AND `table_name` = 'm_rt_time_sharing_statistics' AND `column_name` = 'elec_price_model';
UPDATE `t_column_dict` SET `is_enum` = 1, `code_type` = 'meterIrProcess', `code_type_source` = 'SQL_ENABLE' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'app_type_code';

-- -------------------------------------------------------------
-- D. 建议（未启用，需要人工确认后再放开）：以下字段 SQL 无 m_p_code 证据，
--    但注释/同族语义有候选 code_type，或属于系统内部字段建议取消 is_enum。
-- -------------------------------------------------------------
-- 待确认（取消 is_enum 或补采类型）：m_a_inv_print_flow.type_code —— 打印类别；t_code_dict 无对应类型
-- 待确认（取消 is_enum 或补采类型）：m_c_fc_gn.type_code —— 公共连接点类型；t_code_dict 无对应类型
-- 待确认（取消 is_enum 或补采类型）：m_c_market_userinfo.type_code —— 注册类型 1主体/2自然人；t_code_dict 无对应类型，建议补采或人工确认
-- 待确认：UPDATE `t_column_dict` SET `code_type` = 'psVoltCode', `code_type_source` = 'MANUAL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_market_userinfo' AND `column_name` = 'volt_code';  -- 用电客户供电电压等级，psVoltCode 语义匹配；需确认是否与 m_c_cons.volt_code 同口径
-- 待确认：UPDATE `t_column_dict` SET `code_type` = 'meterTypeCode', `code_type_source` = 'MANUAL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_meter' AND `column_name` = 'type_code';  -- 电能表类型；m_d_meter.type_code 有 SQL 证据 mapping=meterTypeCode，可人工确认后补
-- 待确认（取消 is_enum 或补采类型）：m_c_meter.volt_code —— 电能表电压；m_p_code 可能有 meterVolt 类，需要补采后映射
-- 待确认：UPDATE `t_column_dict` SET `code_type` = 'psVoltCode', `code_type_source` = 'MANUAL' WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'volt_code';  -- 计量点电压等级；psVoltCode 语义匹配，需人工确认
-- 待确认（取消 is_enum 或补采类型）：m_c_sp.type_code —— 受电点类型；t_code_dict 无对应类型
-- 待确认（取消 is_enum 或补采类型）：m_d_lc_equip.type_code —— 负控设备类型；t_code_dict 无对应类型
-- 待确认：UPDATE `t_column_dict` SET `code_type` = 'psVoltCode', `code_type_source` = 'MANUAL' WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'volt_code';  -- 电能表电压；psVoltCode 语义匹配，需人工确认
-- 待确认：UPDATE `t_column_dict` SET `code_type` = 'psVoltCode', `code_type_source` = 'MANUAL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_bulkpur_pq' AND `column_name` = 'volt_code';  -- 字段注释明确写“对应码表 psVoltCode”，可直接补
-- 待确认：UPDATE `t_column_dict` SET `code_type` = 'prcTacticType', `code_type_source` = 'MANUAL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_tactic_snap_arc' AND `column_name` = 'type_code';  -- 定价策略类型；m_c_cons_prc_tactic.type_code 有 SQL 证据=prcTacticType，可人工确认
-- 待确认：UPDATE `t_column_dict` SET `code_type` = 'psVoltCode', `code_type_source` = 'MANUAL' WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'volt_code';  -- 发电客户并网电压等级；psVoltCode 语义匹配，需人工确认
-- 待确认（取消 is_enum 或补采类型）：m_g_tran.type_code —— 区分变压器/高压电动机；t_code_dict 无对应类型
-- 待确认（取消 is_enum 或补采类型）：m_p_syspara.type_code —— 系统参数值类型，属于系统内部字段，可考虑取消 is_enum
-- 待确认：UPDATE `t_column_dict` SET `code_type` = 'prcTacticType', `code_type_source` = 'MANUAL' WHERE `ds_id` = 2 AND `table_name` = 'm_rt_time_sharing_statistics' AND `column_name` = 'prc_tactic_type';  -- 单一制/两部制，prcTacticType 语义完全匹配，建议直接补
-- 待确认：UPDATE `t_column_dict` SET `code_type` = 'psVoltCode', `code_type_source` = 'MANUAL' WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'volt_code';  -- 供电电压；psVoltCode 语义匹配，需人工确认
-- 待确认（取消 is_enum 或补采类型）：m_st_message_template.type_code —— 短信模板分类标识，属于系统内部字段，可考虑取消 is_enum

COMMIT;

-- =============================================================
-- 执行后验证（Lead 用）：
--   SELECT code_type_source, COUNT(*) FROM t_column_dict WHERE ds_id=2 GROUP BY code_type_source;
--   SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND is_enum=1 AND code_type IS NOT NULL;  -- 期望 141（134 原有 + 7 补开）
--   SELECT COUNT(*) FROM t_column_dict WHERE ds_id=2 AND is_enum=1 AND code_type IS NULL;     -- 剩余未映射
--   SELECT COUNT(*) FROM t_column_dict WHERE ds_id=1 AND code_type IS NOT NULL;               -- 必须 0（demo 未被改动）
-- =============================================================
