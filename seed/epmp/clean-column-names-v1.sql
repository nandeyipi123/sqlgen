-- =============================================================
-- O3 核心表字段中文名清洗（ds_id=2，幂等）
-- 由 server/app/tools/clean_epmp_column_names.py 生成
-- 生成时间：2026-12-15 10:41:21
-- 安全：只 UPDATE t_column_dict 且限定 ds_id=2；不触碰案例/问答/评测数据；可重复执行
-- 变更：business_name → 新短名（≤15字）；review_status → 3（人工覆盖，防同步回滚）
-- =============================================================
SET NAMES utf8mb4;
START TRANSACTION;

-- m_a_acct_bal.charge_id  [套话正则]  '本实体记录唯一标识' -> '收费流水ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '收费流水ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_acct_bal' AND `column_name` = 'charge_id';
-- m_a_acct_bal.id  [套话正则]  '本实体记录唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_acct_bal' AND `column_name` = 'id';
-- m_a_inv.charge_id  [空或过长]  None -> '收费流水ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '收费流水ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_inv' AND `column_name` = 'charge_id';
-- m_a_inv.id  [套话正则]  '本实体记录唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_inv' AND `column_name` = 'id';
-- m_a_inv.org_no  [空或过长]  None -> '供电单位编码'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '供电单位编码', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_inv' AND `column_name` = 'org_no';
-- m_a_inv.ver_id  [套话正则]  '本实体记录唯一标识' -> '票据版本ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '票据版本ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_inv' AND `column_name` = 'ver_id';
-- m_a_inv_print_flow.charge_id  [空或过长]  None -> '收费流水ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '收费流水ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_inv_print_flow' AND `column_name` = 'charge_id';
-- m_a_inv_print_flow.rcvbl_amt_id  [套话正则]  '本实体记录唯一标识' -> '应收电费ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '应收电费ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_inv_print_flow' AND `column_name` = 'rcvbl_amt_id';
-- m_a_inv_ver.id  [套话正则]  '本实体记录唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_inv_ver' AND `column_name` = 'id';
-- m_a_pay_flow.acct_id  [套话正则、表内同名]  '本实体记录唯一标识' -> '账务ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '账务ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_pay_flow' AND `column_name` = 'acct_id';
-- m_a_pay_flow.cashchk_id  [套话正则、表内同名]  '本实体记录唯一标识' -> '收费校验ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '收费校验ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_pay_flow' AND `column_name` = 'cashchk_id';
-- m_a_pay_flow.id  [套话正则]  '本实体记录唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_pay_flow' AND `column_name` = 'id';
-- m_a_pay_flow.pay_mode  [套话正则]  '引用国家电网公司营销管理代码类集' -> '缴费方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '缴费方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_pay_flow' AND `column_name` = 'pay_mode';
-- m_a_pay_flow.rcved_date  [空或过长]  'null' -> '实收日期'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '实收日期', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_pay_flow' AND `column_name` = 'rcved_date';
-- m_a_pc_tran.id  [套话正则]  '本实体记录唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_pc_tran' AND `column_name` = 'id';
-- m_a_prepay_flow.acct_no  [空或过长]  None -> '记账编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记账编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_prepay_flow' AND `column_name` = 'acct_no';
-- m_a_prepay_flow.charge_id  [套话正则、表内同名]  '本实体记录唯一标识' -> '收费流水ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '收费流水ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_prepay_flow' AND `column_name` = 'charge_id';
-- m_a_prepay_flow.id  [套话正则]  '本实体记录唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_prepay_flow' AND `column_name` = 'id';
-- m_a_prepay_flow.note_id  [套话正则、表内同名]  '本实体记录唯一标识' -> '票据ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '票据ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_prepay_flow' AND `column_name` = 'note_id';
-- m_a_rcvbl_flow.acct_no  [空或过长]  None -> '记账编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记账编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow' AND `column_name` = 'acct_no';
-- m_a_rcvbl_flow.id  [套话正则]  '本实体记录唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow' AND `column_name` = 'id';
-- m_a_rcvbl_flow.pay_mode  [套话正则]  '引用国家电网公司营销管理代码类集' -> '缴费方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '缴费方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow' AND `column_name` = 'pay_mode';
-- m_a_rcvbl_flow.period_num  [空或过长]  None -> '应收期数'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '应收期数', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow' AND `column_name` = 'period_num';
-- m_a_rcvbl_flow_arc.acct_no  [空或过长]  None -> '记账编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记账编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'acct_no';
-- m_a_rcvbl_flow_arc.file_name  [空或过长]  'null' -> '文件名'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '文件名', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'file_name';
-- m_a_rcvbl_flow_arc.id  [套话正则]  '本实体记录唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'id';
-- m_a_rcvbl_flow_arc.last_chg  [空或过长]  'null' -> '上次调尾'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '上次调尾', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'last_chg';
-- m_a_rcvbl_flow_arc.opr_id  [空或过长]  None -> '操作批号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '操作批号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'opr_id';
-- m_a_rcvbl_flow_arc.org_no  [空或过长]  None -> '供电单位编码'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '供电单位编码', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'org_no';
-- m_a_rcvbl_flow_arc.pay_mode  [套话正则]  '引用国家电网公司营销管理代码类集' -> '缴费方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '缴费方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'pay_mode';
-- m_a_rcvbl_flow_arc.relate_no  [空或过长]  'null' -> '关联编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '关联编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'relate_no';
-- m_a_rcvbl_flow_arc.remind_sect_no  [空或过长]  'null' -> '催费段编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '催费段编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'remind_sect_no';
-- m_a_rcvbl_flow_arc.sent_num  [空或过长]  'null' -> '发送次数'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '发送次数', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'sent_num';
-- m_a_rcvbl_flow_arc.this_chg  [空或过长]  'null' -> '本次调尾'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '本次调尾', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcvbl_flow_arc' AND `column_name` = 'this_chg';
-- m_a_rcved_flow.charge_id  [套话正则、表内同名]  '本实体记录唯一标识' -> '收费流水ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '收费流水ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcved_flow' AND `column_name` = 'charge_id';
-- m_a_rcved_flow.id  [套话正则]  '本实体记录唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcved_flow' AND `column_name` = 'id';
-- m_a_rcved_flow.note_id  [套话正则、表内同名]  '本实体记录唯一标识' -> '票据ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '票据ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcved_flow' AND `column_name` = 'note_id';
-- m_a_rcved_flow.rcvbl_amt_id  [套话正则、表内同名]  '本实体记录唯一标识' -> '应收电费ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '应收电费ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_a_rcved_flow' AND `column_name` = 'rcvbl_amt_id';
-- m_c_cert.cust_id  [套话正则]  '本实体记录的唯一标识' -> '客户ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '客户ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cert' AND `column_name` = 'cust_id';
-- m_c_cert.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cert' AND `column_name` = 'id';
-- m_c_cons.elec_type_code  [套话正则、空或过长]  '用电客户的用电类别分类 引用国家电网公司营销管理代码类集' -> '用电类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '用电类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'elec_type_code';
-- m_c_cons.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'id';
-- m_c_cons.lode_attr_code  [套话正则、空或过长]  '负荷的重要程度分类 引用国家电网公司营销管理代码类集' -> '负荷重要程度'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '负荷重要程度', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'lode_attr_code';
-- m_c_cons.note_type_code  [套话正则、空或过长]  '用电客户每月电费默认打印的票据类型 引用国家电网公司营销管理代码类集' -> '票据类型'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '票据类型', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'note_type_code';
-- m_c_cons.shift_no  [套话正则、空或过长]  '用电客户的生产班次分类 引用国家电网公司营销管理代码类集' -> '生产班次'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '生产班次', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'shift_no';
-- m_c_cons.trade_code  [空或过长]  '用电客户的行业分类代码 引用国标GB/T 4754-2002' -> '行业类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '行业类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons' AND `column_name` = 'trade_code';
-- m_c_cons_prc.cons_id  [套话正则]  '考虑到用户电价和用电客户关联的性能' -> '用电客户ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '用电客户ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'cons_id';
-- m_c_cons_prc.elec_type_code  [套话正则、空或过长]  '用电客户的用电类别分类 引用国家电网公司营销管理代码类集' -> '用电类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '用电类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'elec_type_code';
-- m_c_cons_prc.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'id';
-- m_c_cons_prc.pf_std_code  [套话正则]  '引用国家电网公司营销管理代码类集' -> '功率因数标准'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '功率因数标准', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'pf_std_code';
-- m_c_cons_prc.prc_code  [套话正则]  '通常根据用户的电压等级、用电类别' -> '电价代码'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电价代码', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'prc_code';
-- m_c_cons_prc.sp_id  [套话正则]  '本实体记录的唯一标识' -> '受电点ID'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '受电点ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc' AND `column_name` = 'sp_id';
-- m_c_cons_prc_tactic.ba_calc_mode  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '基本电费计算方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '基本电费计算方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc_tactic' AND `column_name` = 'ba_calc_mode';
-- m_c_cons_prc_tactic.cons_id  [套话正则]  '考虑到用户定价策略和用电客户关联的性能' -> '用电客户ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '用电客户ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc_tactic' AND `column_name` = 'cons_id';
-- m_c_cons_prc_tactic.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc_tactic' AND `column_name` = 'id';
-- m_c_cons_prc_tactic.org_no  [空或过长]  None -> '供电单位编码'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '供电单位编码', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc_tactic' AND `column_name` = 'org_no';
-- m_c_cons_prc_tactic.pf_eval_mode  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '功率因数考核方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '功率因数考核方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc_tactic' AND `column_name` = 'pf_eval_mode';
-- m_c_cons_prc_tactic.sp_id  [套话正则]  '本实体记录的唯一标识' -> '受电点ID'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '受电点ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cons_prc_tactic' AND `column_name` = 'sp_id';
-- m_c_contact.cust_id  [套话正则]  '本实体记录的唯一标识' -> '客户ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '客户ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_contact' AND `column_name` = 'cust_id';
-- m_c_contact.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_contact' AND `column_name` = 'id';
-- m_c_cust.credit_level_code  [套话正则、空或过长]  '通过信用评估评估出来的客户的信用等级 引用国家电网公司营销管理代码类集' -> '客户信用等级'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '客户信用等级', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cust' AND `column_name` = 'credit_level_code';
-- m_c_cust.economy_type_code  [空或过长]  '企业客户的经济类型 来自于ＧＢ １２４０２ 《经济类型代码》第一级' -> '客户经济类型'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '客户经济类型', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cust' AND `column_name` = 'economy_type_code';
-- m_c_cust.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cust' AND `column_name` = 'id';
-- m_c_cust.industry_code  [套话正则]  '客户的产业分类 引用国家电网公司营销管理代码类集' -> '产业分类'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '产业分类', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cust' AND `column_name` = 'industry_code';
-- m_c_cust.risk_level_code  [套话正则、空或过长]  '通过风险评估评估出的客户的风险等级 引用国家电网公司营销管理代码类集' -> '客户风险等级'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '客户风险等级', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cust' AND `column_name` = 'risk_level_code';
-- m_c_cust.value_level_code  [空或过长]  '通过价值评估评出出来的客户的价值等级 引用于国网标准代码集5110.135 客户' -> '客户价值等级'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '客户价值等级', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cust' AND `column_name` = 'value_level_code';
-- m_c_cust.vip_flag  [空或过长]  '通过VIP认定认定的客户是否属于VIP 客户的标志 Y代表VIP客户' -> 'VIP客户标志'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = 'VIP客户标志', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cust' AND `column_name` = 'vip_flag';
-- m_c_cust.vip_level  [套话正则、空或过长]  '通过VIP 认证认证的客户的VIP等级 引用国家电网公司营销管理代码类集' -> 'VIP等级'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = 'VIP等级', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_cust' AND `column_name` = 'vip_level';
-- m_c_fc_gc.abso_mode  [套话正则、空或过长]  '发电客户发电量的消纳方式 引用国家电网公司营销管理代码类集' -> '消纳方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '消纳方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'abso_mode';
-- m_c_fc_gc.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'create_time';
-- m_c_fc_gc.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'create_user';
-- m_c_fc_gc.cust_id  [套话正则]  '本实体记录的唯一标识' -> '客户ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '客户ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'cust_id';
-- m_c_fc_gc.elec_type_code  [套话正则、空或过长]  '发电客户的用电类别分类 引用国家电网公司营销管理代码类集' -> '用电类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '用电类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'elec_type_code';
-- m_c_fc_gc.gc_no  [套话正则、空或过长]  '发电客户的外部标识 引用国家电网公司营销管理代码类集' -> '发电用户编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '发电用户编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'gc_no';
-- m_c_fc_gc.manage_agency  [表内同名]  '管理机构' -> '管理机构'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '管理机构', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'manage_agency';
-- m_c_fc_gc.manage_org  [表内同名]  '管理机构' -> '并网管理类型'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '并网管理类型', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'manage_org';
-- m_c_fc_gc.trade_code  [空或过长]  '发电客户的行业分类代码 引用国标GB/T 4754-2002' -> '行业类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '行业类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'trade_code';
-- m_c_fc_gc.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'update_time';
-- m_c_fc_gc.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gc' AND `column_name` = 'update_user';
-- m_c_fc_gn.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn' AND `column_name` = 'create_time';
-- m_c_fc_gn.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn' AND `column_name` = 'create_user';
-- m_c_fc_gn.gn_volt  [空或过长]  '公共连接点的电压等级代码 引用《国家电网公司信息分类与代码体系－综合代码类集－电' -> '并网电压等级'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '并网电压等级', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn' AND `column_name` = 'gn_volt';
-- m_c_fc_gn.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn' AND `column_name` = 'id';
-- m_c_fc_gn.linein_mode  [套话正则]  '线路的进线方式 引用国家电网公司营销管理代码类集' -> '线路进线方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '线路进线方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn' AND `column_name` = 'linein_mode';
-- m_c_fc_gn.phase_code  [套话正则]  '接入的相数分类 引用国家电网公司营销管理代码类集' -> '接入相数'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '接入相数', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn' AND `column_name` = 'phase_code';
-- m_c_fc_gn.protect_mode  [套话正则]  '引用国家电网公司营销管理代码类集' -> '继电保护方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '继电保护方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn' AND `column_name` = 'protect_mode';
-- m_c_fc_gn.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn' AND `column_name` = 'update_time';
-- m_c_fc_gn.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn' AND `column_name` = 'update_user';
-- m_c_fc_gn_mp_rela.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn_mp_rela' AND `column_name` = 'create_time';
-- m_c_fc_gn_mp_rela.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn_mp_rela' AND `column_name` = 'create_user';
-- m_c_fc_gn_mp_rela.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn_mp_rela' AND `column_name` = 'id';
-- m_c_fc_gn_mp_rela.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn_mp_rela' AND `column_name` = 'update_time';
-- m_c_fc_gn_mp_rela.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_gn_mp_rela' AND `column_name` = 'update_user';
-- m_c_fc_mechanism.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism' AND `column_name` = 'create_time';
-- m_c_fc_mechanism.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism' AND `column_name` = 'create_user';
-- m_c_fc_mechanism.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism' AND `column_name` = 'id';
-- m_c_fc_mechanism.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism' AND `column_name` = 'update_time';
-- m_c_fc_mechanism.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism' AND `column_name` = 'update_user';
-- m_c_fc_mechanism_det.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism_det' AND `column_name` = 'create_time';
-- m_c_fc_mechanism_det.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism_det' AND `column_name` = 'create_user';
-- m_c_fc_mechanism_det.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism_det' AND `column_name` = 'id';
-- m_c_fc_mechanism_det.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism_det' AND `column_name` = 'update_time';
-- m_c_fc_mechanism_det.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_mechanism_det' AND `column_name` = 'update_user';
-- m_c_fc_proinfo.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_proinfo' AND `column_name` = 'create_time';
-- m_c_fc_proinfo.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_proinfo' AND `column_name` = 'create_user';
-- m_c_fc_proinfo.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_proinfo' AND `column_name` = 'id';
-- m_c_fc_proinfo.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_proinfo' AND `column_name` = 'update_time';
-- m_c_fc_proinfo.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_proinfo' AND `column_name` = 'update_user';
-- m_c_fc_proinfo_gc_rela.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_proinfo_gc_rela' AND `column_name` = 'create_time';
-- m_c_fc_proinfo_gc_rela.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_proinfo_gc_rela' AND `column_name` = 'create_user';
-- m_c_fc_proinfo_gc_rela.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_proinfo_gc_rela' AND `column_name` = 'id';
-- m_c_fc_proinfo_gc_rela.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_proinfo_gc_rela' AND `column_name` = 'update_time';
-- m_c_fc_proinfo_gc_rela.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_fc_proinfo_gc_rela' AND `column_name` = 'update_user';
-- m_c_meter.comm_factory  [空或过长]  '通信模块厂家 对应codetype=negconCommunicationFac' -> '通信模块厂家'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '通信模块厂家', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_meter' AND `column_name` = 'comm_factory';
-- m_c_meter.comm_model_code  [空或过长]  '通信模块型号 对应codetype=negconCommunicationMod' -> '通信模块型号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '通信模块型号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_meter' AND `column_name` = 'comm_model_code';
-- m_c_meter.id  [套话正则]  '本实体记录的唯一标识号' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_meter' AND `column_name` = 'id';
-- m_c_meter_read.id  [套话正则]  '本实体记录的唯一标识号' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_meter_read' AND `column_name` = 'id';
-- m_c_meter_read.meter_id  [套话正则]  '本实体记录的唯一标识号' -> '电能表ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电能表ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_meter_read' AND `column_name` = 'meter_id';
-- m_c_mp.ll_calc_mode  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '线损计算方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '线损计算方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'll_calc_mode';
-- m_c_mp.md_type_code  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '计量装置分类'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '计量装置分类', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'md_type_code';
-- m_c_mp.meas_mode  [空或过长]  None -> '计量方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '计量方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'meas_mode';
-- m_c_mp.mp_sect_id  [套话正则、表内同名]  '本实体记录的唯一标识' -> '计量点段ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '计量点段ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'mp_sect_id';
-- m_c_mp.poweroff_flag  [空或过长]  '针对含有多个计量点的费控用户可对需要保电的计量点设置不可停电' -> '保电不可停电标志'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '保电不可停电标志', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'poweroff_flag';
-- m_c_mp.sp_id  [套话正则、表内同名]  '本实体记录的唯一标识' -> '受电点ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '受电点ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'sp_id';
-- m_c_mp.tariff_id  [套话正则、表内同名]  '本实体记录的唯一标识' -> '电价ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电价ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'tariff_id';
-- m_c_mp.tl_calc_mode  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '变损计算方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '变损计算方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'tl_calc_mode';
-- m_c_mp.wiring_mode  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '接线方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '接线方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_mp' AND `column_name` = 'wiring_mode';
-- m_c_sp.cons_id  [套话正则]  '本实体记录的唯一标识' -> '用电客户ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '用电客户ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_sp' AND `column_name` = 'cons_id';
-- m_c_sp.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_sp' AND `column_name` = 'id';
-- m_c_sp.lock_mode  [套话正则、空或过长]  '受电点的自备电源的闭锁方式代码 引用国家电网公司营销管理代码类集' -> '自备电源闭锁方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '自备电源闭锁方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_sp' AND `column_name` = 'lock_mode';
-- m_c_sp.ps_num_code  [套话正则、空或过长]  '受电点的接入电源的数目 引用国家电网公司营销管理代码类集' -> '接入电源数量'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '接入电源数量', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_sp' AND `column_name` = 'ps_num_code';
-- m_c_sp.spare_power_flag  [套话正则、空或过长]  '受电点的是否有自备电源 引用国家电网公司营销管理代码类集' -> '自备电源标志'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '自备电源标志', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_sp' AND `column_name` = 'spare_power_flag';
-- m_c_sp.type_code  [套话正则]  '受电点的类型 引用国家电网公司营销管理代码类集' -> '受电点类型'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '受电点类型', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_c_sp' AND `column_name` = 'type_code';
-- m_d_meter.ap_pre_level_code  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '有功准确度等级'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '有功准确度等级', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'ap_pre_level_code';
-- m_d_meter.bar_code  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '条形码'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '条形码', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'bar_code';
-- m_d_meter.both_way_calc  [表内同名]  '01是/02否' -> '双向计算标志'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '双向计算标志', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'both_way_calc';
-- m_d_meter.cc_prevent_flag  [表内同名]  '01是/02否' -> '防窃电标志'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '防窃电标志', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'cc_prevent_flag';
-- m_d_meter.comm_factory  [空或过长]  '通信模块厂家 对应codetype=negconCommunicationFac' -> '通信模块厂家'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '通信模块厂家', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'comm_factory';
-- m_d_meter.comm_model_code  [空或过长]  '通信模块型号 对应codetype=negconCommunicationMod' -> '通信模块型号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '通信模块型号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'comm_model_code';
-- m_d_meter.const_code  [表内同名]  '电能表常数' -> '电能表常数'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电能表常数', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'const_code';
-- m_d_meter.demand_meter_flag  [表内同名]  '01是/02否' -> '需量电能表标志'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '需量电能表标志', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'demand_meter_flag';
-- m_d_meter.doc_type_code  [表内同名]  '01' -> '资料流转类型'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '资料流转类型', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'doc_type_code';
-- m_d_meter.hard_ver  [表内同名]  '不同的时期' -> '硬件版本'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '硬件版本', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'hard_ver';
-- m_d_meter.harmonic_meas_falg  [表内同名]  '01是/02否' -> '谐波测量标志'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '谐波测量标志', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'harmonic_meas_falg';
-- m_d_meter.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'id';
-- m_d_meter.meas_theory  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '电能表原理'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电能表原理', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'meas_theory';
-- m_d_meter.multirate_falg  [表内同名]  '01是/02否' -> '多费率标志'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '多费率标志', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'multirate_falg';
-- m_d_meter.pr_code  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '计量设备产权'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '计量设备产权', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'pr_code';
-- m_d_meter.prepay_flag  [表内同名]  '01是/02否' -> '预付费标志'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '预付费标志', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'prepay_flag';
-- m_d_meter.rated_current  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '额定电流'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '额定电流', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'rated_current';
-- m_d_meter.rp_constant  [表内同名]  '电能表常数' -> '无功电能表常数'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '无功电能表常数', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'rp_constant';
-- m_d_meter.rp_pre_level_code  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '无功准确度等级'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '无功准确度等级', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'rp_pre_level_code';
-- m_d_meter.soft_ver  [表内同名]  '不同的时期' -> '软件版本'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '软件版本', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'soft_ver';
-- m_d_meter.volt_code  [表内同名]  '01' -> '电压等级'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电压等级', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'volt_code';
-- m_d_meter.wiring_mode  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '接线方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '接线方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_d_meter' AND `column_name` = 'wiring_mode';
-- m_e_cat_prc.disc_mode  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '优惠方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '优惠方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cat_prc' AND `column_name` = 'disc_mode';
-- m_e_cat_prc.elec_type_code  [套话正则、空或过长]  '引用国家电网公司营销管理代码类集5110.4 用电类别分类与代码' -> '用电类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '用电类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cat_prc' AND `column_name` = 'elec_type_code';
-- m_e_cat_prc.para_vn  [空或过长]  None -> '电价版本'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电价版本', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cat_prc' AND `column_name` = 'para_vn';
-- m_e_cat_prc.prc_code  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '电价代码'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电价代码', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cat_prc' AND `column_name` = 'prc_code';
-- m_e_cons_prc_amt_arc.elec_type_code  [套话正则、空或过长]  '用电客户的用电类别分类 引用国家电网公司营销管理代码类集' -> '用电类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '用电类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_prc_amt_arc' AND `column_name` = 'elec_type_code';
-- m_e_cons_prc_amt_arc.para_vn  [空或过长]  None -> '电价版本'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电价版本', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_prc_amt_arc' AND `column_name` = 'para_vn';
-- m_e_cons_snap_arc.app_code  [空或过长]  None -> '申请编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '申请编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'app_code';
-- m_e_cons_snap_arc.cons_no  [套话正则]  '用户的外部标识 引用国家电网公司营销管理代码类集' -> '户号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '户号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'cons_no';
-- m_e_cons_snap_arc.elec_type_code  [套话正则、空或过长]  '用电客户的用电类别分类 引用国家电网公司营销管理代码类集' -> '用电类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '用电类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'elec_type_code';
-- m_e_cons_snap_arc.note_type_code  [套话正则、空或过长]  '用电客户每月电费默认打印的票据类型 引用国家电网公司营销管理代码类集' -> '票据类型'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '票据类型', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'note_type_code';
-- m_e_cons_snap_arc.trade_type_code  [空或过长]  '用电客户的行业分类代码 引用国标GB/T 4754-2002' -> '行业类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '行业类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_cons_snap_arc' AND `column_name` = 'trade_type_code';
-- m_e_consprc_snap_arc.elec_type_code  [套话正则、空或过长]  '用电客户的用电类别分类 引用国家电网公司营销管理代码类集' -> '用电类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '用电类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_snap_arc' AND `column_name` = 'elec_type_code';
-- m_e_consprc_snap_arc.pf_std_code  [套话正则]  '引用国家电网公司营销管理代码类集' -> '功率因数标准'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '功率因数标准', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_consprc_snap_arc' AND `column_name` = 'pf_std_code';
-- m_e_gc_snap_arc.abso_mode  [套话正则、空或过长]  '发电客户发电量的消纳方式 引用国家电网公司营销管理代码类集' -> '消纳方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '消纳方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'abso_mode';
-- m_e_gc_snap_arc.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'create_time';
-- m_e_gc_snap_arc.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'create_user';
-- m_e_gc_snap_arc.gc_no  [套话正则、空或过长]  '发电客户的外部标识 引用国家电网公司营销管理代码类集' -> '发电用户编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '发电用户编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'gc_no';
-- m_e_gc_snap_arc.gc_type_code  [套话正则、空或过长]  '发电客户的发电方式编码 引用国家电网公司营销管理代码类集' -> '发电方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '发电方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'gc_type_code';
-- m_e_gc_snap_arc.trade_type_code  [空或过长]  '发电客户的行业分类代码 引用国标GB/T 4754-2002' -> '行业类别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '行业类别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'trade_type_code';
-- m_e_gc_snap_arc.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'update_time';
-- m_e_gc_snap_arc.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_gc_snap_arc' AND `column_name` = 'update_user';
-- m_e_mp_para_snap_arc.app_code  [空或过长]  None -> '申请编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '申请编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'app_code';
-- m_e_mp_para_snap_arc.ll_calc_code  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '线损计算方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '线损计算方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'll_calc_code';
-- m_e_mp_para_snap_arc.meas_mode  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '计量方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '计量方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'meas_mode';
-- m_e_mp_para_snap_arc.mp_id  [套话正则]  '本实体记录的唯一标识' -> '计量点ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '计量点ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_e_mp_para_snap_arc' AND `column_name` = 'mp_id';
-- m_g_line.ll_calc_mode  [套话正则]  '引用国家电网公司营销管理代码类集' -> '线损计算方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '线损计算方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_g_line' AND `column_name` = 'll_calc_mode';
-- m_g_tran.cool_mode  [表内同名]  '引用' -> '变压器冷却方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '变压器冷却方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_g_tran' AND `column_name` = 'cool_mode';
-- m_g_tran.due_date  [空或过长]  '针对以下情况设计 减容期满后的用户以及新装、增容用户' -> '减容到期日期'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '减容到期日期', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_g_tran' AND `column_name` = 'due_date';
-- m_g_tran.ms_flag  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '电源用途'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电源用途', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_g_tran' AND `column_name` = 'ms_flag';
-- m_g_tran.tran_type  [空或过长]  None -> '变压器类型'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '变压器类型', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_g_tran' AND `column_name` = 'tran_type';
-- m_g_tran.ts_alg_flag  [表内同名]  '引用' -> '变损计算方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '变损计算方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_g_tran' AND `column_name` = 'ts_alg_flag';
-- m_g_tran.wire_group_code  [套话正则、表内同名]  '引用国家电网公司营销管理代码类集' -> '变压器接线组别'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '变压器接线组别', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_g_tran' AND `column_name` = 'wire_group_code';
-- m_p_code.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_p_code' AND `column_name` = 'create_time';
-- m_p_code.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_p_code' AND `column_name` = 'create_user';
-- m_p_code.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_p_code' AND `column_name` = 'update_time';
-- m_p_code.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_p_code' AND `column_name` = 'update_user';
-- m_p_syspara.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_p_syspara' AND `column_name` = 'id';
-- m_p_syspara.order_no  [空或过长]  None -> '排序号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '排序号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_p_syspara' AND `column_name` = 'order_no';
-- m_p_syspara.org_no  [表内同名]  '参数值的单位' -> '参数所属单位编码'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '参数所属单位编码', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_p_syspara' AND `column_name` = 'org_no';
-- m_p_syspara.unit  [表内同名]  '参数值的单位' -> '参数值单位'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '参数值单位', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_p_syspara' AND `column_name` = 'unit';
-- m_p_syspara_value.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_p_syspara_value' AND `column_name` = 'id';
-- m_p_syspara_value.para_id  [套话正则]  '本实体记录的唯一标识' -> '系统参数ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '系统参数ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_p_syspara_value' AND `column_name` = 'para_id';
-- m_r_coll_obj.cp_no  [套话正则]  '本实体记录的唯一标识' -> '采集点编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '采集点编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_coll_obj' AND `column_name` = 'cp_no';
-- m_r_coll_obj.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_coll_obj' AND `column_name` = 'create_time';
-- m_r_coll_obj.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_coll_obj' AND `column_name` = 'create_user';
-- m_r_coll_obj.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_coll_obj' AND `column_name` = 'id';
-- m_r_coll_obj.meter_id  [套话正则]  '本实体记录的唯一标识号' -> '电能表ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '电能表ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_coll_obj' AND `column_name` = 'meter_id';
-- m_r_coll_obj.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_coll_obj' AND `column_name` = 'update_time';
-- m_r_coll_obj.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_coll_obj' AND `column_name` = 'update_user';
-- m_r_data_arc.app_no  [空或过长]  None -> '申请编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '申请编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'app_no';
-- m_r_data_arc.cons_no  [套话正则]  '用户的外部标识 引用国家电网公司营销管理代码类集' -> '户号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '户号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'cons_no';
-- m_r_data_arc.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'id';
-- m_r_data_arc.last_mr_num  [空或过长]  None -> '上次抄见示数'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '上次抄见示数', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'last_mr_num';
-- m_r_data_arc.mr_digit  [空或过长]  None -> '抄见位数'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '抄见位数', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'mr_digit';
-- m_r_data_arc.mr_plan_no  [套话正则]  '本实体记录外部唯一标识' -> '抄表计划编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '抄表计划编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'mr_plan_no';
-- m_r_data_arc.t_factor  [空或过长]  None -> '综合倍率'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '综合倍率', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 't_factor';
-- m_r_data_arc.this_read  [空或过长]  None -> '本次抄见示数'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '本次抄见示数', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_data_arc' AND `column_name` = 'this_read';
-- m_r_oper_activity.id  [套话正则]  '本实体记录的唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_oper_activity' AND `column_name` = 'id';
-- m_r_plan_arc.app_no  [空或过长]  None -> '申请编号'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '申请编号', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_plan_arc' AND `column_name` = 'app_no';
-- m_r_plan_arc.id  [套话正则]  '本实体记录外部唯一标识' -> '记录ID'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '记录ID', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_plan_arc' AND `column_name` = 'id';
-- m_r_sect.group_no  [空或过长]  '为方便抄表管理抄表员自定义的抄表段组将多个抄表段归纳起来的名称' -> '抄表段组名称'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '抄表段组名称', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_r_sect' AND `column_name` = 'group_no';
-- m_s_app_arc.abso_mode  [套话正则、空或过长]  '发电客户发电量的消纳方式 引用国家电网公司营销管理代码类集' -> '消纳方式'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '消纳方式', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'abso_mode';
-- m_s_app_arc.client_type  [空或过长]  '01-微信 02-APP 03-客服 04-营销系统' -> '受理渠道'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '受理渠道', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'client_type';
-- m_s_app_arc.prio_code  [表内同名]  '用户重要性等级' -> '用户重要性等级'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '用户重要性等级', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'prio_code';
-- m_s_app_arc.rrio_code  [表内同名]  '用户重要性等级' -> '客户重要性等级'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '客户重要性等级', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_arc' AND `column_name` = 'rrio_code';
-- m_s_app_data_arc.if_standard  [表内同名]  '是否使用标准套图' -> '是否标准套图'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '是否标准套图', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_data_arc' AND `column_name` = 'if_standard';
-- m_s_app_data_arc.use_code  [表内同名]  '是否使用标准套图' -> '标准套图使用标志'（表字段规则）
UPDATE `t_column_dict` SET `business_name` = '标准套图使用标志', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_s_app_data_arc' AND `column_name` = 'use_code';
-- m_s_market_push_log.create_time  [空或过长]  None -> '创建时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_s_market_push_log' AND `column_name` = 'create_time';
-- m_s_market_push_log.create_user  [空或过长]  None -> '创建人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '创建人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_s_market_push_log' AND `column_name` = 'create_user';
-- m_s_market_push_log.update_time  [空或过长]  None -> '更新时间'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新时间', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_s_market_push_log' AND `column_name` = 'update_time';
-- m_s_market_push_log.update_user  [空或过长]  None -> '更新人'（字段名规则）
UPDATE `t_column_dict` SET `business_name` = '更新人', `review_status` = 3 WHERE `ds_id` = 2 AND `table_name` = 'm_s_market_push_log' AND `column_name` = 'update_user';

COMMIT;

-- 验证（执行后）：
--   SELECT COUNT(*) FROM t_column_dict c JOIN t_table_dict t ON t.table_name=c.table_name AND t.ds_id=c.ds_id
--    WHERE c.ds_id=2 AND t.pool_status=1 AND c.is_deprecated=0
--      AND c.business_name REGEXP '本实体记录|考虑到|引用国家电网|用以唯一标识|通常根据|用于标识|营销管理代码|详见|参见|说明见';  -- 期望 0
