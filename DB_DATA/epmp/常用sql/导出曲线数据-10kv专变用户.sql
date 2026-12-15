SELECT
  x.id 公司编码,x.`name` 公司名称,a.org_no 单位编号,o.`name` 单位名称,
	a.tg_no 台区编号,
	a.tg_name 台区名称,
	a.tg_cap as '台区容量',
	cons.cons_no as '户号',
  cons.contract_cap 合同容量,
  cons.run_cap 在运容量,
	c.mp_no as 计量点编号,
	c.mp_name as 计量点名称,
	dm.made_no 表号,
	p2.`name` 表计类型,
  p7.name 接线方式,
	para.area_code regionNo,
  para.terminal_addr  localNo,
	obj.coll_port pn,
	if(cp.cp_type_code = 0,'低压',if(cp.cp_type_code = 1,'专变',if(cp.cp_type_code = 2,'公变',if(cp.cp_type_code = 3,'变电站','未知')))) as '采集终端类型',
	if(dm.id is null,'有计量点，但无电表信息',if(obj.id is null,'无采集档案','')) '备注',
	c.type_code,
	p3.`name` 计量点类型,
	p4.`name` 计量点用途,
	cm.t_factor as  '倍率',
	case curve.f_type
	when 'currentA' then 'A相电流'
	when 'currentB' then 'B相电流'
	when 'currentC' then 'C相电流'

	when 'voltageA' then 'A相电压'
	when 'voltageB' then 'B相电压'
	when 'voltageC' then 'C相电压'

	when 'activePowerA' then 'A相有功功率'
	when 'activePowerB' then 'B相有功功率'
	when 'activePowerC' then 'C相有功功率'
	when 'activePowerT' then '总有功功率'
	when 'powerFactorT' then '总功率因素'

	when 'energyActive' then '正向有功示值'
	when 'energyActiveReverse' then '反向有功示数'

	when 'amountActive' then '正向有功电量'
	when 'amountActiveReverse' then '反向有功电量'

	end '数据类型',
	curve.*,
NULL
FROM
	wj_pro_epmp.m_g_tg a
	join wj_pro_epmp.ac_org o on a.org_no=o.id
	join wj_pro_epmp.ac_org x on left(o.id,7)=x.id
	join wj_pro_epmp.m_c_mp c on c.tg_id = a.id  -- and c.usage_type_code = '02'
	join wj_pro_epmp.m_c_meter_mp_rela d on c.id=d.mp_id
	join wj_pro_epmp.m_c_meter cm on d.meter_id=cm.id
	join wj_pro_epmp.m_d_meter dm on d.meter_id=dm.id
	join wj_pro_epmp.m_p_code p2 on p2.code_type='meterTypeCode' and p2.`value`=dm.type_code and p2.take_effect_flag=1
 	join wj_pro_epmp.m_r_coll_obj obj on  cm.id = obj.meter_id and obj.mp_id=cm.mp_id
	join wj_pro_epmp.m_c_cons cons on cons.id = obj.cons_id and cons.volt_code='AC00101'
 	left JOIN wj_pro_epmp.m_r_tmnl_run tmnl ON tmnl.id = obj.collector_id  AND obj.cp_no = tmnl.cp_no
	left JOIN wj_pro_epmp.m_r_cp cp on cp.cp_no = tmnl.cp_no
	left JOIN wj_pro_epmp.m_r_cp_comm_para para ON para.cp_no = cp.cp_no
	left join wj_pro_epmp.m_p_code p3 on p3.code_type='mpSortCode' and p3.`value`=c.type_code
	left join wj_pro_epmp.m_p_code p4 on p4.code_type='usageTypeCode' and p4.`value`=c.usage_type_code
  left join wj_pro_epmp.m_p_code p7 on p7.code_type='wiringMode' and p7.value=cm.wiring_mode

	left JOIN wj_pro_hbase.col_curve_count curve ON (obj.coll_port = curve.f_pn AND para.area_code = curve.f_region AND para.terminal_addr = curve.f_local)
	 and curve.f_createDate >= 20261015
	 and curve.f_createDate <=  20261031
	and curve.f_type in ( "currentA","currentB","currentC","voltageA","voltageB","voltageC","activePowerA","activePowerB","activePowerC","activePowerT","energyActive","amountActive","amountActiveReverse","powerFactorT")

WHERE 1=1
and a.pub_priv_flag='02'
-- 			and a.org_no = 510043402 -- 供电所
 			and left(a.org_no,7) = 5100123 -- 公司
-- 			and a.tg_no in ("043402000651","043402000285","043403001235")
-- and cons.cons_no in ('012115001914','012115064046','012115007128','012114020142','012114020123','012115037461','012115025452','012114020135','012106042967','012115037338')

-- 		and f_region = 818		  		and f_local  = 21507 		and f_pn = 174
-- and dm.made_no in (110083363200)
-- and dm.id =  '434010003201'

	order by dm.made_no,curve.f_createDate ,f_type

	;