"""数据中台（GaussDB / suncd_dws）营销 4 库元数据同步、清洗与空壳校验库生成工具。

目标 Schema（均归属 ds_id=2「营销系统」）：
- wj_pro_epmp          营销核心库（保留存量 100 张核心池与已审核中文名，补齐新增业务表与高质量注释）
- wj_pro_collect_data  采集业务库（跳过 0 行临时测试表，补齐表/字段中文名，默认未入池 pool_status=0）
- wj_pro_hbase         采集宽表/HBase 库（剔除外表/stage/sync_lock/rowkey，补齐表/字段中文名与大表必填分区键，默认未入池）
- wj_pro_ntwx          网厅/微信缴费库（剔除 qrtz_*/sys_log_copy*/tmp_*，补齐表/字段中文名，默认未入池）

用法：
  # 1) 从已导出的 JSON 快照生成清洗产物 + 平台库同步 SQL + MySQL 8.0 空壳 DDL
  python -m app.tools.sync_dws_marketing \
      --from-json /path/to/dws_4schemas_raw.json \
      --out-platform-sql /path/to/sync_platform.sql \
      --out-mysql-ddl /path/to/empty_schemas_ddl.sql \
      --out-report /path/to/cleaning_report.md

  # 2) 直接连接内网中台拉取（通过环境变量 DWS_PASSWORD 传密码）
  DWS_PASSWORD=... python -m app.tools.sync_dws_marketing --host 10.11.13.36 --port 8000 --dbname suncd_dws --user jiasr ...
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any

TARGET_SCHEMAS: tuple[str, ...] = (
    "wj_pro_epmp",
    "wj_pro_collect_data",
    "wj_pro_hbase",
    "wj_pro_ntwx",
)

# 不进入字典字段列表的 ETL 技术水印列（空壳校验表仍保留，避免真实 SQL 引用时 EXPLAIN 报错）
SKIP_DICT_COLUMNS = {"_fdl_update_timestamp"}

# ---------- 表级剔除规则 ----------
EXCLUDED_EXACT: dict[str, set[str]] = {
    "wj_pro_epmp": {
        "m_a_acct_bal_adjust_20260625",
        "xls_cat_prc_info",
    },
    "wj_pro_collect_data": {
        "tongwang_user_all",
        "tongwang_user_all_result",
    },
    "wj_pro_hbase": set(),
    "wj_pro_ntwx": {
        "sys_log_copy",
        "sys_log_copy2",
        "tmp_check_mysql_syn",
    },
}


def should_exclude_table(schema: str, table_name: str, kind: str) -> str | None:
    """返回剔除原因；None 表示保留。"""
    tn = table_name.lower()
    if kind == "f":
        return "外部映射表(foreign table)"
    if tn in EXCLUDED_EXACT.get(schema, set()):
        return "临时/备份/导入表"
    if schema == "wj_pro_hbase":
        if tn.endswith("_stage"):
            return "Spark/HBase同步暂存表(*_stage)"
        if tn.endswith("_sync_lock"):
            return "同步锁表(*_sync_lock)"
        if tn.endswith("_rowkey"):
            return "HBase行键辅助索引表(*_rowkey)"
    if schema == "wj_pro_ntwx":
        if tn.startswith("qrtz_"):
            return "Quartz定时调度系统表(qrtz_*)"
        if tn.startswith("tmp_"):
            return "临时表(tmp_*)"
    return None


# ---------- 亿级/千万级大表必填过滤字段（用于 sql_guard 拦截无日期全表扫描） ----------
REQUIRED_FILTER_COLS: dict[str, str] = {
    "wj_pro_hbase.collection_day_freeze_energy_wide_v2_spark": "freeze_date",
    "wj_pro_hbase.collection_load_curve_96_wide_spark": "curve_date",
    "wj_pro_hbase.collection_harmonic_curve_96_wide_spark": "curve_date",
    "wj_pro_hbase.collection_day_freeze_harmonic_wide_v2_spark": "freeze_date",
    "wj_pro_hbase.collection_patrol_electric_metric": "patrol_date",
    "wj_pro_hbase.collection_patrol_electric_metric_col": "patrol_date",
    "wj_pro_hbase.col_curve": "f_createDate,data_date",
    "wj_pro_hbase.col_d_active_energy": "f_createDate,data_date",
    "wj_pro_hbase.col_d_active_energy_reverse": "f_createDate",
    "wj_pro_hbase.col_0c_f025": "data_date,recordTime",
    "wj_pro_hbase.col_a0d_f210": "f_createDate,data_date",
    "wj_pro_collect_data.col_0c_f025": "recordTime",
    "wj_pro_collect_data.col_d_active_energy_2024": "createDate",
    "wj_pro_collect_data.col_d_active_energy_2026": "createDate",
    "wj_pro_collect_data.col_d_statistics": "countDate",
    "wj_pro_collect_data.cost_control_recharge_record": "rechargeTime",
    "wj_pro_ntwx.ntwx_pay_course": "operationTime",
    "wj_pro_ntwx.ntwx_pay_record": "operationTime,payTime",
}

# ---------- 人工校验的高质量表中文名（覆盖无注释/注释不规范的新库表及 epmp 新增表） ----------
TABLE_BUSINESS_NAMES: dict[str, str] = {
    # wj_pro_epmp 新增业务表
    "wj_pro_epmp.cons_mp_info": "用户计量点基础信息视图",
    "wj_pro_epmp.m_a_rca_tactic_det": "远程费控策略应用执行明细表",
    "wj_pro_epmp.m_c_cust_agreement": "供用电客户协议表",
    "wj_pro_epmp.m_c_market_user_day_pq": "市场化用户日清分电量表",
    "wj_pro_epmp.m_c_meter_chg_log": "业扩换表记录表",
    "wj_pro_epmp.m_e_base_amt": "基本电费计算结果表",
    "wj_pro_epmp.m_g_dll_chkunit_pq": "考核单元日线损结果表",
    "wj_pro_epmp.m_i_fault_powercut": "故障停电信息表",
    "wj_pro_epmp.t_dictionary": "系统通用字典表",
    # wj_pro_collect_data
    "wj_pro_collect_data.col_0c_f025": "采集实时三相功率电压电流表(F25)",
    "wj_pro_collect_data.col_d_active_energy_2024": "2024年日冻结正向有功示数表",
    "wj_pro_collect_data.col_d_active_energy_2026": "2026年日冻结正向有功示数表",
    "wj_pro_collect_data.col_d_statistics": "采集终端日抄通率统计表",
    "wj_pro_collect_data.col_terminal_event": "采集终端异常事件记录表",
    "wj_pro_collect_data.col_terminal_wireless_signal": "698终端4G无线信号采集结果表",
    "wj_pro_collect_data.cost_control_command_record": "费控参数下发命令记录表",
    "wj_pro_collect_data.cost_control_meter_curve_data": "费控电表曲线采集数据表",
    "wj_pro_collect_data.cost_control_meter_transmission_data": "费控电表透传数据记录表",
    "wj_pro_collect_data.cost_control_recharge_record": "费控电表充值记录表",
    "wj_pro_collect_data.industryuser": "工业及重点用户采集档案宽表",
    "wj_pro_collect_data.l_channel": "终端通信信道历史记录表",
    "wj_pro_collect_data.l_channel_state": "终端通信信道当前在线状态表",
    "wj_pro_collect_data.l_channel_state_statistics": "供电所终端在线率日统计表",
    "wj_pro_collect_data.p_a09_f001": "终端版本及通信模块参数表(F001)",
    "wj_pro_collect_data.p_a0a_f010_pn": "电能表停送电状态及测量点参数表",
    "wj_pro_collect_data.p_a0c_f002": "终端主站通信参数配置表(F002)",
    "wj_pro_collect_data.p_a0c_f011_terminal_status": "终端抄表状态监控表(F011)",
    # wj_pro_hbase
    "wj_pro_hbase.collection_day_freeze_energy_wide_v2_spark": "日冻结电量宽表(Spark/含户号表号)",
    "wj_pro_hbase.collection_load_curve_96_wide_spark": "96点负荷曲线宽表(Spark/含户号表号)",
    "wj_pro_hbase.collection_harmonic_curve_96_wide_spark": "96点谐波曲线宽表(Spark)",
    "wj_pro_hbase.collection_day_freeze_harmonic_wide_v2_spark": "日冻结谐波电量宽表(Spark)",
    "wj_pro_hbase.collection_patrol_electric_metric": "巡测电气指标明细表(行存)",
    "wj_pro_hbase.collection_patrol_electric_metric_col": "巡测电气指标明细表(列存)",
    "wj_pro_hbase.collection_patrol_clock": "巡测电能表时钟偏差表",
    "wj_pro_hbase.collection_patrol_meter_status": "巡测电能表运行状态字表",
    "wj_pro_hbase.collection_patrol_battery": "巡测电能表电池电压表",
    "wj_pro_hbase.collection_patrol_ext_param": "巡测电能表扩展参数表",
    "wj_pro_hbase.v_patrol_vc_wide": "巡测三相电压电流宽视图(行存)",
    "wj_pro_hbase.v_patrol_vc_wide_col": "巡测三相电压电流宽视图(列存)",
    "wj_pro_hbase.col_curve": "原始96点采集曲线表(HBase)",
    "wj_pro_hbase.col_d_active_energy": "日冻结正向有功示数表(HBase)",
    "wj_pro_hbase.col_d_active_energy_reverse": "日冻结反向有功示数表(HBase)",
    "wj_pro_hbase.col_0c_f025": "实时三相功率电压电流表(HBase-F25)",
    "wj_pro_hbase.col_a0d_f210": "费控表剩余电量与剩余金额表(HBase-F210)",
    "wj_pro_hbase.col_d_active_max_demand": "日冻结正向有功最大需量表",
    "wj_pro_hbase.col_d_active_max_demand_reverse": "日冻结反向有功最大需量表",
    "wj_pro_hbase.col_m_active_max_demand": "月冻结正向有功最大需量表",
    "wj_pro_hbase.col_m_active_max_demand_reverse": "月冻结反向有功最大需量表",
    "wj_pro_hbase.col_m_reactive_max_demand": "月冻结正向无功最大需量表",
    "wj_pro_hbase.col_m_reactive_max_demand_reverse": "月冻结反向无功最大需量表",
    # wj_pro_ntwx
    "wj_pro_ntwx.ac_org": "网厅组织机构映射表(APP跳转)",
    "wj_pro_ntwx.business_progress": "网厅业扩业务进度表",
    "wj_pro_ntwx.dz_mch_re": "商户对账结果表",
    "wj_pro_ntwx.dz_wx_re": "微信支付对账结果表",
    "wj_pro_ntwx.epm_push_record": "营销欠费催缴推送记录表",
    "wj_pro_ntwx.epm_push_record_prc": "营销电价/电费推送明细记录表",
    "wj_pro_ntwx.ntwx_agency_electricity": "网厅代购电业务记录表",
    "wj_pro_ntwx.ntwx_allow_pay": "允许网厅缴费户号白名单表",
    "wj_pro_ntwx.ntwx_area_relation": "网厅与营销区域编码对照表",
    "wj_pro_ntwx.ntwx_bill_record": "网厅账单推送记录表",
    "wj_pro_ntwx.ntwx_blackout_info": "网厅停电公告信息表",
    "wj_pro_ntwx.ntwx_elecaccount": "网厅绑定电力户号档案表",
    "wj_pro_ntwx.ntwx_electricity_bill": "网厅用户电费账单明细表",
    "wj_pro_ntwx.ntwx_fans_message": "微信粉丝客服消息记录表",
    "wj_pro_ntwx.ntwx_img_text_material": "微信图文素材表",
    "wj_pro_ntwx.ntwx_map_info": "营业厅网点地图信息表",
    "wj_pro_ntwx.ntwx_msgboard": "网厅用户留言板表",
    "wj_pro_ntwx.ntwx_news_classify": "网厅新闻资讯分类表",
    "wj_pro_ntwx.ntwx_org": "网厅供电公司配置表",
    "wj_pro_ntwx.ntwx_other_material": "微信多媒体素材表",
    "wj_pro_ntwx.ntwx_pay_course": "网厅缴费订单状态流转历程表",
    "wj_pro_ntwx.ntwx_pay_record": "网厅用户缴费订单明细表",
    "wj_pro_ntwx.ntwx_pay_record_merge": "网厅合并支付订单记录表",
    "wj_pro_ntwx.ntwx_picture": "网厅附件图片记录表",
    "wj_pro_ntwx.ntwx_push_electricity_record": "网厅电费账单消息发送记录表",
    "wj_pro_ntwx.ntwx_push_record": "网厅消息群发推送记录表",
    "wj_pro_ntwx.ntwx_query_static": "网厅渠道访问与业务办理统计表",
    "wj_pro_ntwx.ntwx_reply": "微信公众号自动回复规则表",
    "wj_pro_ntwx.ntwx_statistics": "网厅按单位绑定与缴费日汇总统计表",
    "wj_pro_ntwx.ntwx_turn_code": "网厅转供电专攻码商户表",
    "wj_pro_ntwx.ntwx_user": "网厅/微信注册用户表",
    "wj_pro_ntwx.ntwx_user_elecaccount": "网厅用户与电力户号绑定关系表",
    "wj_pro_ntwx.ntwx_user_info": "网厅微信/QQ用户资料表",
    "wj_pro_ntwx.pe_prepaid_order": "网厅预付费购电申请工单表",
    "wj_pro_ntwx.sys_cfg": "网厅系统参数配置表",
    "wj_pro_ntwx.sys_log": "网厅系统操作日志表",
    "wj_pro_ntwx.wx_pay": "微信支付状态记录表",
}

# ---------- 通用采集/宽表/网厅字段中文名词典（无注释字段自动补齐） ----------
COMMON_COL_NAMES: dict[str, str] = {
    "id": "主键ID",
    "rowkey": "HBase行键",
    "run_id": "批次运行ID",
    "mp_id": "计量点标识",
    "mpno": "计量点编号",
    "mpname": "计量点名称",
    "cons_id": "用户标识",
    "cons_no": "用户编号",
    "consno": "用户编号",
    "consname": "用户名称",
    "elecaccount": "电力户号",
    "meter_id": "电能表标识",
    "meterid": "电能表标识",
    "meter_no": "电能表表号",
    "meter_address": "电能表通信地址",
    "address": "电能表通信地址",
    "org_id": "供电单位编号",
    "orgid": "供电单位编号",
    "org_no": "供电单位编号",
    "orgno": "供电单位编号",
    "orgname": "供电单位名称",
    "orgcode": "供电单位编码",
    "porgid": "上级公司编号",
    "porgname": "上级公司名称",
    "tgno": "台区编号",
    "tgname": "台区名称",
    "lineid": "线路标识",
    "transid": "台区/变压器标识",
    "terminalid": "终端标识",
    "cp_no": "采集点编号",
    "region": "行政区划码",
    "regionno": "行政区划码",
    "f_region": "行政区划码",
    "local": "终端逻辑地址",
    "localno": "终端逻辑地址",
    "f_local": "终端逻辑地址",
    "pn": "测量点号",
    "f_pn": "测量点号",
    "protocol": "通讯规约",
    "terminalprotocol": "终端通讯规约",
    "comm_prot_no": "通讯规约编号",
    "t_factor": "综合倍率",
    "cpu_type": "表计规范类型",
    "cputype": "表计规范类型",
    "metertype": "表计类型",
    "termtype": "终端类型",
    "freeze_date": "冻结日期",
    "curve_date": "曲线日期",
    "curve_code": "曲线数据类型代码",
    "channel": "数据通道",
    "patrol_date": "巡测日期",
    "patrol_hour": "巡测小时",
    "patrol_time": "巡测时间",
    "metric_type": "电气指标类型",
    "data_date": "数据日期",
    "f_createdate": "采集日期",
    "createdate": "创建日期",
    "creattime": "创建时间",
    "create_time": "创建时间",
    "createtime": "创建时间",
    "update_time": "更新时间",
    "updatetime": "更新时间",
    "record_time": "采集记录时间",
    "recordtime": "采集记录时间",
    "f_recordtime": "采集记录时间",
    "recv_time": "主站接收时间",
    "f_type": "曲线数据类型",
    "type": "类型",
    "state": "状态",
    "status": "状态",
    "ip": "IP地址",
    "port": "端口号",
    "channelid": "通信信道编号",
    "msa": "主站地址",
    "plan_id": "巡测计划ID",
    "cycle_key": "巡测周期键",
    "val_total": "总值",
    "val_a": "A相值",
    "val_b": "B相值",
    "val_c": "C相值",
    "unit": "计量单位",
    "tsuid": "时序指标ID",
    "item_code": "扩展数据项编码",
    "value_text": "参数文本值",
    "value_json": "参数JSON值",
    "raw_items_json": "原始数据项JSON",
    "clock_battery_v": "时钟电池电压",
    "poweroff_battery_v": "停电抄表电池电压",
    "meter_date": "电能表时钟日期",
    "meter_time": "电能表时钟时间",
    "meter_week": "电能表星期",
    "meter_datetime": "电能表完整时间",
    "drift_sec": "时钟偏差(秒)",
    "status_word_1": "电表运行状态字1",
    "status_word_3": "电表运行状态字3",
    "status_word_all": "电表完整状态字",
    "clock_battery_low": "时钟电池欠压标志",
    "poweroff_battery_low": "停电电池欠压标志",
    "battery_low": "电池欠压标志",
    "close_status": "拉合闸状态",
    "alert_status": "告警状态",
    "protect_status": "保电状态",
    "voltage_a": "A相电压",
    "voltage_b": "B相电压",
    "voltage_c": "C相电压",
    "voltagea": "A相电压",
    "voltageb": "B相电压",
    "voltagec": "C相电压",
    "current_a": "A相电流",
    "current_b": "B相电流",
    "current_c": "C相电流",
    "currenta": "A相电流",
    "currentb": "B相电流",
    "currentc": "C相电流",
    "zerosequencecurrent": "零序电流",
    "active_power_t": "总有功功率",
    "activepowert": "总有功功率",
    "activepowera": "A相有功功率",
    "activepowerb": "B相有功功率",
    "activepowerc": "C相有功功率",
    "reactivepowert": "总无功功率",
    "reactivepowera": "A相无功功率",
    "reactivepowerb": "B相无功功率",
    "reactivepowerc": "C相无功功率",
    "apparentpowert": "总视在功率",
    "apparentpowera": "A相视在功率",
    "apparentpowerb": "B相视在功率",
    "apparentpowerc": "C相视在功率",
    "power_factor_t": "总功率因数",
    "powerfactort": "总功率因数",
    "powerfactora": "A相功率因数",
    "powerfactorb": "B相功率因数",
    "powerfactorc": "C相功率因数",
    "total": "总示数",
    "tip": "尖示数",
    "peak": "峰示数",
    "same": "平示数",
    "flat": "平示数",
    "valley": "谷示数",
    "f_total": "总示数/总需量",
    "f_tip": "尖示数/尖需量",
    "f_peak": "峰示数/峰需量",
    "f_same": "平示数/平需量",
    "f_valley": "谷示数/谷需量",
    "f_totaltime": "总最大需量发生时间",
    "f_tiptime": "尖最大需量发生时间",
    "f_peaktime": "峰最大需量发生时间",
    "f_sametime": "平最大需量发生时间",
    "f_valleytime": "谷最大需量发生时间",
    "f_buynum": "购电次数",
    "f_remainenergy": "剩余电量",
    "f_remainmoney": "剩余金额",
    "f_sumenergy": "累计购电量",
    "f_summoney": "累计购电金额",
    "f_overdraftenergy": "透支电量",
    "f_overdraftlimit": "透支门限",
    "f_alarmenergy": "报警电量",
    "f_failenergy": "跳闸门限电量",
    "forward_active_total": "正向有功总示数",
    "forward_active_tip": "正向有功尖示数",
    "forward_active_peak": "正向有功峰示数",
    "forward_active_flat": "正向有功平示数",
    "forward_active_valley": "正向有功谷示数",
    "forward_active_record_time": "正向有功记录时间",
    "reverse_active_total": "反向有功总示数",
    "reverse_active_tip": "反向有功尖示数",
    "reverse_active_peak": "反向有功峰示数",
    "reverse_active_flat": "反向有功平示数",
    "reverse_active_valley": "反向有功谷示数",
    "reverse_active_record_time": "反向有功记录时间",
    "forward_reactive_total": "正向无功总示数",
    "forward_reactive_tip": "正向无功尖示数",
    "forward_reactive_peak": "正向无功峰示数",
    "forward_reactive_flat": "正向无功平示数",
    "forward_reactive_valley": "正向无功谷示数",
    "forward_reactive_record_time": "正向无功记录时间",
    "reverse_reactive_total": "反向无功总示数",
    "reverse_reactive_tip": "反向无功尖示数",
    "reverse_reactive_peak": "反向无功峰示数",
    "reverse_reactive_flat": "反向无功平示数",
    "reverse_reactive_valley": "反向无功谷示数",
    "reverse_reactive_record_time": "反向无功记录时间",
    "forward_active_harmonic_total": "正向有功谐波总电量",
    "forward_active_harmonic_tip": "正向有功谐波尖电量",
    "forward_active_harmonic_peak": "正向有功谐波峰电量",
    "forward_active_harmonic_flat": "正向有功谐波平电量",
    "forward_active_harmonic_valley": "正向有功谐波谷电量",
    "forward_active_harmonic_record_time": "正向有功谐波记录时间",
    "reverse_active_harmonic_total": "反向有功谐波总电量",
    "reverse_active_harmonic_tip": "反向有功谐波尖电量",
    "reverse_active_harmonic_peak": "反向有功谐波峰电量",
    "reverse_active_harmonic_flat": "反向有功谐波平电量",
    "reverse_active_harmonic_valley": "反向有功谐波谷电量",
    "reverse_active_harmonic_record_time": "反向有功谐波记录时间",
    "voltage_harmonic_ratio": "电压谐波含有率",
    "voltage_harmonic_record_time": "电压谐波记录时间",
    "current_harmonic_ratio": "电流谐波含有率",
    "current_harmonic_record_time": "电流谐波记录时间",
    "mobile": "手机号码",
    "useraccount": "网厅用户账号",
    "userid": "用户ID",
    "username": "用户姓名",
    "payid": "支付订单号",
    "payids": "合并支付子订单号集合",
    "payprice": "订单金额",
    "paystatus": "支付状态",
    "paybuyerid": "支付买家账号",
    "cfgappid": "应用配置ID",
    "appid": "应用ID",
    "target": "推送目标账号",
    "filename": "文件名称",
    "prccode": "电价代码",
    "catprcname": "目录电价名称",
    "electype": "用电类别",
    "usage_type_code": "计量点用途代码",
    "calc_mode": "电量计算方式",
    "fc_cust_type": "发电客户类型",
    "vendor": "终端厂家代码",
    "devid": "终端设备编号",
    "softver": "软件版本号",
    "softdate": "软件发布日期",
    "procver": "规约版本号",
    "hardver": "硬件版本号",
    "harddate": "硬件发布日期",
    "iccid": "SIM卡ICCID",
    "erc": "事件记录代码(ERC)",
    "key": "事件键",
    "value": "事件值",
    "context": "事件详情内容",
    "numsmeter": "电表总数",
    "isbusy": "是否抄表繁忙",
    "isfinish": "是否抄表完成",
    "numssuccessmeter": "抄表成功电表数",
    "numssuccessmajormeter": "重点表抄表成功数",
    "startreadertime": "开始抄表时间",
    "stopreadertime": "结束抄表时间",
    "baud": "波特率",
    "rates": "费率数",
    "digit": "整数位数",
    "decimal": "小数位数",
    "major": "用户大类",
    "minor": "用户小类",
    "big_major": "用户大类",
    "idx": "序号",
    "source": "数据来源",
    "remark": "备注",
    "trough": "谷示数",
    "buynum": "购电次数",
    "remainmoney": "剩余金额",
    "org": "所属单位",
    "occurtime": "发生时间",
    "occur": "发生时间",
    "terminaltype": "终端类型",
    "typename": "类型名称",
    "assetmodelname": "资产型号名称",
    "manufacturername": "生产厂家名称",
    "manufacturedate": "出厂日期",
    "lastsendtime": "最后发送时间",
    "upgradetime": "升级时间",
    "datasendtype": "数据发送类型",
    "openid": "微信OpenID",
    "content": "内容",
    "data": "数据内容",
    "params": "参数",
    "message_type": "消息类型",
    "message": "消息内容",
    "priority": "优先级",
    "create_date": "创建日期",
    "updatedate": "更新日期",
    "orgpid": "上级组织机构ID",
    "submchid": "子商户号",
    "all_name": "单位全称",
    "orderno": "订单编号",
    "needhandle": "是否需要处理",
    "conscode": "用户编号",
    "transactor": "经办人/办理人",
    "idcardno": "身份证号码",
    "elecaccout": "电力户号",
    "clock": "终端时钟",
    "masterip": "主站主用IP",
    "masterport": "主站主用端口",
    "reserveip": "主站备用IP",
    "reserveport": "主站备用端口",
    "terminalip": "终端IP",
    "terminalmask": "终端子网掩码",
    "terminalgateway": "终端网关",
    "apn": "APN接入点",
    "sendstate": "下发状态",
    "newregion": "新行政区划码",
    "newlocal": "新终端逻辑地址",
}


def clean_comment_to_business_name(raw_comment: str, col_name: str) -> str:
    """将中台原始注释清洗为简洁可读的中文业务名（<= 40字，去掉换行/冗余前缀/枚举长尾巴）。"""
    text = (raw_comment or "").strip()
    if text:
        # 取第一非空行
        first_line = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
        # 去掉开头编号或 "表名:" 式前缀后保留简洁语义
        first_line = re.sub(r"\s+", " ", first_line)
        # 截取冒号/括号/句号前的核心短语，避免把大段说明塞进 business_name
        short = re.split(r"[。；;]|(?:引用国家电网)", first_line)[0].strip()
        short = re.sub(r"^(?:本实体记录(?:的)?|描述|表示实体属性|用于描述)", "", short).strip(" ：:")
        if 1 <= len(short) <= 45:
            return short
        if len(short) > 45:
            return short[:42].rstrip(" ，,、:：") + "..."

    # 无注释时：96点曲线字段模式匹配
    m_pt = re.fullmatch(r"point_(\d{1,2})", col_name, flags=re.I)
    if m_pt:
        n = int(m_pt.group(1))
        return f"第{n:02d}点采集值"
    m_f = re.fullmatch(r"f_(\d{1,2})", col_name, flags=re.I)
    if m_f:
        n = int(m_f.group(1))
        return f"第{n}点采集值"

    # 词典精准命中
    key = col_name.lower()
    if key in COMMON_COL_NAMES:
        return COMMON_COL_NAMES[key]
    return col_name


def clean_table_comment(raw_comment: str) -> str | None:
    text = re.sub(r"\s+", " ", (raw_comment or "").strip())
    return text[:500] if text else None


def pg_type_to_mysql(pg_type: str) -> str:
    """将 GaussDB / PostgreSQL 数据类型安全转换为 MySQL 8.0 空壳表列类型。"""
    t = pg_type.strip().lower()
    if t.startswith("character varying("):
        m = re.search(r"\((\d+)\)", t)
        n = int(m.group(1)) if m else 255
        # MySQL 单行最大 65535 字节（utf8mb4 每字符 4 字节），超长 varchar 转 TEXT 避免 Row size too large
        return f"VARCHAR({n})" if n <= 512 else "TEXT"
    if t in ("character varying", "text", "clob", "json", "jsonb"):
        return "TEXT"
    if t.startswith("character(") or t.startswith("char("):
        m = re.search(r"\((\d+)\)", t)
        n = int(m.group(1)) if m else 32
        return f"VARCHAR({n})" if n <= 255 else "TEXT"
    if t.startswith("numeric(") or t.startswith("decimal("):
        return t.replace("numeric", "DECIMAL").replace("decimal", "DECIMAL")
    if t in ("numeric", "decimal"):
        return "DECIMAL(20,4)"
    if t in ("bigint", "int8"):
        return "BIGINT"
    if t in ("integer", "int", "int4"):
        return "INT"
    if t in ("smallint", "int2", "tinyint"):
        return "SMALLINT"
    if t in ("double precision", "float8"):
        return "DOUBLE"
    if t in ("real", "float4"):
        return "FLOAT"
    if t.startswith("timestamp"):
        return "DATETIME"
    if t == "date":
        return "DATE"
    if t.startswith("time"):
        return "TIME"
    if t in ("boolean", "bool"):
        return "TINYINT(1)"
    if t in ("bytea", "blob"):
        return "LONGBLOB"
    return "VARCHAR(255)"


def sql_str(value: str | None) -> str:
    if value is None:
        return "NULL"
    escaped = value.replace("\\", "\\\\").replace("'", "''")
    return f"'{escaped}'"


def fetch_raw_from_dws(host: str, port: int, dbname: str, user: str, password: str) -> dict[str, list[dict[str, Any]]]:
    import psycopg

    conn = psycopg.connect(
        host=host, port=port, dbname=dbname, user=user, password=password,
        connect_timeout=15, autocommit=True,
    )
    data: dict[str, list[dict[str, Any]]] = {}
    with conn.cursor() as cur:
        for sch in TARGET_SCHEMAS:
            cur.execute(
                """
                SELECT c.oid, c.relname, c.relkind, COALESCE(c.reltuples, 0)::bigint,
                       obj_description(c.oid, 'pg_class')
                FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = %s AND c.relkind IN ('r','p','v','m','f')
                ORDER BY c.relname;
                """,
                (sch,),
            )
            tables = []
            for oid, relname, relkind, est_rows, tbl_cmt in cur.fetchall():
                cur.execute(
                    """
                    SELECT a.attnum, a.attname, pg_catalog.format_type(a.atttypid, a.atttypmod),
                           a.attnotnull, col_description(a.attrelid, a.attnum)
                    FROM pg_attribute a
                    WHERE a.attrelid = %s AND a.attnum > 0 AND NOT a.attisdropped
                    ORDER BY a.attnum;
                    """,
                    (oid,),
                )
                cols = [
                    {
                        "pos": r[0],
                        "name": r[1],
                        "type": r[2],
                        "not_null": bool(r[3]),
                        "comment": (r[4] or "").strip(),
                    }
                    for r in cur.fetchall()
                ]
                tables.append(
                    {
                        "table_name": relname,
                        "kind": relkind,
                        "est_rows": int(est_rows),
                        "comment": (tbl_cmt or "").strip(),
                        "columns": cols,
                    }
                )
            data[sch] = tables
    conn.close()
    return data


def build_artifacts(
    raw: dict[str, list[dict[str, Any]]],
    ds_id: int = 2,
    default_schema: str = "wj_pro_epmp",
    jdbc_host_port: str | None = None,
) -> tuple[str, str, str, dict[str, Any]]:
    """生成 (platform_sql, mysql_empty_ddl, markdown_report, stats)。"""
    platform_lines: list[str] = [
        "-- 自动生成：数据中台营销 4 库元数据同步与清洗脚本（幂等，保留现有 epmp 核心池与已审核中文名）",
        "SET NAMES utf8mb4;",
        "START TRANSACTION;",
        "",
        f"-- 1. 升级 ds_id={ds_id} 为「营销系统」，默认 Schema={default_schema}",
        f"UPDATE `t_datasource` SET `display_name` = '营销系统', `db_schema` = {sql_str(default_schema)} WHERE `id` = {ds_id};",
    ]
    if jdbc_host_port:
        platform_lines.append(
            f"UPDATE `t_datasource` SET `jdbc_url` = {sql_str(f'mysql+pymysql://{jdbc_host_port}/{default_schema}?charset=utf8mb4')} WHERE `id` = {ds_id};"
        )

    platform_lines += [
        "",
        f"-- 2. 将存量无前缀的 ds_id={ds_id} 表/字段/枚举平滑迁移至 {default_schema}.<表名>（幂等）",
        f"UPDATE `t_table_dict` SET `schema_name` = {sql_str(default_schema)}, `table_name` = CONCAT({sql_str(default_schema + '.')}, `table_name`) "
        f"WHERE `ds_id` = {ds_id} AND `table_name` NOT LIKE '%.%';",
        f"UPDATE `t_column_dict` SET `table_name` = CONCAT({sql_str(default_schema + '.')}, `table_name`) "
        f"WHERE `ds_id` = {ds_id} AND `table_name` NOT LIKE '%.%';",
        f"UPDATE `t_column_enum` SET `table_name` = CONCAT({sql_str(default_schema + '.')}, `table_name`) "
        f"WHERE `ds_id` = {ds_id} AND `table_name` NOT LIKE '%.%';",
        "",
        "-- 3. 同步并清洗 4 个营销 Schema（wj_pro_epmp 保留存量中文名/入池状态；其余 3 库默认 pool_status=0 未入池）",
    ]

    ddl_lines: list[str] = [
        "-- 自动生成：MySQL 8.0 营销 4 库空壳校验库 DDL（仅建结构，0 数据，供 SCHEMA 档位 EXPLAIN 校验）",
        "SET NAMES utf8mb4;",
        "SET FOREIGN_KEY_CHECKS = 0;",
    ]

    report_lines: list[str] = [
        "# 营销系统 4 库（数据中台 suncd_dws）同步与清洗报告",
        "",
        "- 归属系统：`ds_id = 2`（**营销系统**，默认库 `wj_pro_epmp`）",
        "- 命名规则：统一 `schema.table` 前缀；3 个新增库初始全部 `pool_status = 0`（未入池，案例驱动自动入池）",
        "- 存量保护：`wj_pro_epmp` 现有 100 张核心表、已审核字段中文名与代码表映射 **100% 保留不覆盖**",
        "",
        "## 一、分库同步与清洗汇总",
        "",
        "| Schema | 中台对象总数 | 保留入字典 | 剔除数 | 同步字段数 | 初始入池策略 |",
        "|---|---:|---:|---:|---:|---|",
    ]

    stats: dict[str, Any] = {"schemas": {}}
    excluded_details: list[str] = []
    kept_new_tables: dict[str, list[tuple[str, str, int, str]]] = {}

    for sch in TARGET_SCHEMAS:
        objs = raw.get(sch, [])
        kept = []
        excluded = []
        for obj in objs:
            reason = should_exclude_table(sch, obj["table_name"], obj["kind"])
            if reason:
                excluded.append((obj["table_name"], obj["kind"], reason))
            else:
                kept.append(obj)

        ddl_lines.append("")
        ddl_lines.append(f"CREATE DATABASE IF NOT EXISTS `{sch}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
        ddl_lines.append(f"USE `{sch}`;")

        total_cols_synced = 0
        kept_new_tables[sch] = []

        for obj in kept:
            raw_tn = obj["table_name"]
            full_tn = f"{sch}.{raw_tn}"
            dict_cols = [c for c in obj["columns"] if c["name"].lower() not in SKIP_DICT_COLUMNS]
            total_cols_synced += len(dict_cols)

            raw_tbl_cmt = clean_table_comment(obj["comment"])
            biz_tbl_name = TABLE_BUSINESS_NAMES.get(full_tn) or (
                clean_comment_to_business_name(obj["comment"], raw_tn) if obj["comment"] else raw_tn
            )
            req_cols = REQUIRED_FILTER_COLS.get(full_tn)

            if sch != default_schema or full_tn in TABLE_BUSINESS_NAMES:
                kept_new_tables[sch].append((full_tn, biz_tbl_name, len(dict_cols), req_cols or ""))

            # 平台库 t_table_dict UPSERT：保留存量 epmp 的 business_name / pool_status / is_common
            if sch == default_schema:
                platform_lines.append(
                    "INSERT INTO `t_table_dict` (`ds_id`, `schema_name`, `table_name`, `table_comment`, `business_name`, `column_count`, `is_common`, `pool_status`, `required_filter_cols`, `source`) "
                    f"VALUES ({ds_id}, {sql_str(sch)}, {sql_str(full_tn)}, {sql_str(raw_tbl_cmt)}, {sql_str(biz_tbl_name)}, {len(dict_cols)}, 0, 0, {sql_str(req_cols)}, 'SYNC') "
                    "ON DUPLICATE KEY UPDATE "
                    "`schema_name` = VALUES(`schema_name`), "
                    "`table_comment` = COALESCE(NULLIF(VALUES(`table_comment`), ''), `table_comment`), "
                    "`business_name` = COALESCE(NULLIF(`business_name`, ''), VALUES(`business_name`)), "
                    "`column_count` = VALUES(`column_count`), "
                    "`required_filter_cols` = COALESCE(`required_filter_cols`, VALUES(`required_filter_cols`)), "
                    "`sync_at` = CURRENT_TIMESTAMP;"
                )
            else:
                platform_lines.append(
                    "INSERT INTO `t_table_dict` (`ds_id`, `schema_name`, `table_name`, `table_comment`, `business_name`, `column_count`, `is_common`, `pool_status`, `required_filter_cols`, `source`) "
                    f"VALUES ({ds_id}, {sql_str(sch)}, {sql_str(full_tn)}, {sql_str(raw_tbl_cmt)}, {sql_str(biz_tbl_name)}, {len(dict_cols)}, 0, 0, {sql_str(req_cols)}, 'SYNC') "
                    "ON DUPLICATE KEY UPDATE "
                    "`schema_name` = VALUES(`schema_name`), "
                    "`table_comment` = COALESCE(NULLIF(VALUES(`table_comment`), ''), `table_comment`), "
                    "`business_name` = COALESCE(NULLIF(`business_name`, ''), VALUES(`business_name`)), "
                    "`column_count` = VALUES(`column_count`), "
                    "`required_filter_cols` = COALESCE(VALUES(`required_filter_cols`), `required_filter_cols`), "
                    "`sync_at` = CURRENT_TIMESTAMP;"
                )

            # 平台库 t_column_dict UPSERT
            for col in dict_cols:
                col_name = col["name"]
                col_type = pg_type_to_mysql(col["type"])[:64]
                raw_col_cmt = clean_table_comment(col["comment"])
                biz_col_name = clean_comment_to_business_name(col["comment"], col_name)
                if sch == default_schema:
                    # 存量 epmp 字段绝对不覆盖人工已审核的 business_name / review_status
                    platform_lines.append(
                        "INSERT INTO `t_column_dict` (`ds_id`, `table_name`, `column_name`, `data_type`, `column_comment`, `business_name`, `review_status`, `is_enum`, `source`) "
                        f"VALUES ({ds_id}, {sql_str(full_tn)}, {sql_str(col_name)}, {sql_str(col_type)}, {sql_str(raw_col_cmt)}, {sql_str(biz_col_name)}, 1, 0, 'SYNC') "
                        "ON DUPLICATE KEY UPDATE "
                        "`data_type` = VALUES(`data_type`), "
                        "`column_comment` = COALESCE(NULLIF(VALUES(`column_comment`), ''), `column_comment`), "
                        "`business_name` = COALESCE(NULLIF(`business_name`, ''), VALUES(`business_name`)), "
                        "`sync_at` = CURRENT_TIMESTAMP;"
                    )
                else:
                    platform_lines.append(
                        "INSERT INTO `t_column_dict` (`ds_id`, `table_name`, `column_name`, `data_type`, `column_comment`, `business_name`, `review_status`, `is_enum`, `source`) "
                        f"VALUES ({ds_id}, {sql_str(full_tn)}, {sql_str(col_name)}, {sql_str(col_type)}, {sql_str(raw_col_cmt)}, {sql_str(biz_col_name)}, 1, 0, 'SYNC') "
                        "ON DUPLICATE KEY UPDATE "
                        "`data_type` = VALUES(`data_type`), "
                        "`column_comment` = COALESCE(NULLIF(VALUES(`column_comment`), ''), `column_comment`), "
                        "`business_name` = COALESCE(NULLIF(`business_name`, ''), VALUES(`business_name`)), "
                        "`sync_at` = CURRENT_TIMESTAMP;"
                    )

            # MySQL 8.0 空壳表 DDL（包含全部真实列含 _fdl_update_timestamp；100+ 列宽表用 TEXT/DOUBLE 避免行宽溢出）
            col_defs = []
            wide_table = len(obj["columns"]) >= 60
            for col in obj["columns"]:
                cname = col["name"].replace("`", "``")
                mtype = pg_type_to_mysql(col["type"])
                if wide_table and mtype.startswith("VARCHAR("):
                    mtype = "VARCHAR(64)"
                col_defs.append(f"  `{cname}` {mtype} NULL")
            ddl_lines.append(f"CREATE TABLE IF NOT EXISTS `{raw_tn}` (\n" + ",\n".join(col_defs) + "\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;")

        policy = "保留存量100核心表，新增表未入池" if sch == default_schema else "全部未入池（案例驱动自动入池）"
        report_lines.append(
            f"| `{sch}` | {len(objs)} | **{len(kept)}** | {len(excluded)} | {total_cols_synced} | {policy} |"
        )
        stats["schemas"][sch] = {
            "total": len(objs),
            "kept": len(kept),
            "excluded": len(excluded),
            "cols": total_cols_synced,
        }
        if excluded:
            excluded_details.append(f"### `{sch}` 剔除清单（{len(excluded)} 项）")
            for tn, kind, reason in excluded:
                excluded_details.append(f"- `{tn}` (`{kind}`) — {reason}")
            excluded_details.append("")

    platform_lines += ["", "COMMIT;"]
    ddl_lines += ["", "SET FOREIGN_KEY_CHECKS = 1;"]

    report_lines += ["", "## 二、新增库及 `wj_pro_epmp` 新增业务表清洗明细", ""]
    for sch in TARGET_SCHEMAS:
        items = kept_new_tables.get(sch) or []
        if not items:
            continue
        report_lines.append(f"### `{sch}`（{len(items)} 张）")
        report_lines.append("")
        report_lines.append("| 完整表名 | 清洗后中文名 | 字段数 | 大表必填过滤字段 |")
        report_lines.append("|---|---|---:|---|")
        for full_tn, biz, ccnt, req in items:
            req_txt = f"`{req}`" if req else "-"
            report_lines.append(f"| `{full_tn}` | {biz} | {ccnt} | {req_txt} |")
        report_lines.append("")

    if excluded_details:
        report_lines += ["## 三、已剔除的垃圾/暂存/调度表清单", ""] + excluded_details

    return "\n".join(platform_lines), "\n".join(ddl_lines), "\n".join(report_lines), stats


def main() -> None:
    parser = argparse.ArgumentParser(description="同步并清洗数据中台营销 4 库元数据")
    parser.add_argument("--from-json", help="从已导出的原始 JSON 读取（离线可重复执行）")
    parser.add_argument("--host", default="10.11.13.36")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--dbname", default="suncd_dws")
    parser.add_argument("--user", default="jiasr")
    parser.add_argument("--ds-id", type=int, default=2)
    parser.add_argument("--jdbc-host-port", default=None, help="可选：如 127.0.0.1:3306 或 mysql:3306")
    parser.add_argument("--out-platform-sql", required=True)
    parser.add_argument("--out-mysql-ddl", required=True)
    parser.add_argument("--out-report", required=True)
    args = parser.parse_args()

    if args.from_json:
        raw = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
    else:
        password = os.environ.get("DWS_PASSWORD", "")
        if not password:
            raise SystemExit("缺少环境变量 DWS_PASSWORD")
        raw = fetch_raw_from_dws(args.host, args.port, args.dbname, args.user, password)

    platform_sql, mysql_ddl, report_md, stats = build_artifacts(
        raw, ds_id=args.ds_id, jdbc_host_port=args.jdbc_host_port
    )
    Path(args.out_platform_sql).write_text(platform_sql, encoding="utf-8")
    Path(args.out_mysql_ddl).write_text(mysql_ddl, encoding="utf-8")
    Path(args.out_report).write_text(report_md, encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
