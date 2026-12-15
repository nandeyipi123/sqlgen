
	select
			porg.`name` '县公司',
			org.`name` '供电所',
			psVoltCode.`name` as '电压等级',
			line.line_no '线路编号',
			line.line_name '线路名称',
			tg.tg_no as '台区编号',
			tg.tg_cap as '台区容量',
			CONCAT("`",tran.frst_run_date) as '设备首次运行日期',
			tranModel.`name` as '设备型号',
			tg.tg_name '台区名称',
			mp.mp_no as '计量点编号',
			tg.pub_priv_flag as '公专变标识(台区是0.公变或者1.专变)',

			mp.mp_name as '计量点名称',
			usageTypeCode.`name` as '计量点类型',

			(case cp.cp_type_code
			when '00' then '低压'
			when '01' then '专变'
			when '02' then '公变'
			when '03' then '变电站'
			else '未知'
			end)
			as '终端类型',



			para.area_code as '区域码',
			para.terminal_addr as '地址码',
			obj.coll_port as '测点',
			meter.made_no_int  as '表号',
			meter.t_factor as  '倍率',

			case cu.f_type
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

			when 'powerFactorA' then 'A相功率因素'
			when 'powerFactorB' then 'B相功率因素'
			when 'powerFactorC' then 'C相功率因素'
			when 'powerFactorT' then '总功率因素'

			when 'energyActive' then '正向有功示值'
			end '数据类型',

			cu.* ,
			null
		from
				wj_pro_epmp.m_r_tmnl_run a
			INNER JOIN wj_pro_epmp.m_d_lc_equip b ON a.id = b.id
			INNER JOIN wj_pro_epmp.m_r_cp cp ON cp.cp_no = a.cp_no
			inner join wj_pro_epmp.m_g_tg tg on cp.tg_id = tg.id
			INNER JOIN wj_pro_epmp.m_g_tran tran on tran.tg_id = tg.id
			inner join wj_pro_epmp.m_g_line_tg_rela rela on rela.tg_id = tg.id and rela_flag = 1
			inner join wj_pro_epmp.m_g_line line on line.id = rela.line_id
			INNER JOIN wj_pro_epmp.m_r_cp_comm_para para ON para.cp_no = cp.cp_no
			INNER JOIN wj_pro_epmp.m_r_coll_obj obj on obj.cp_no = a.cp_no
			INNER JOIN wj_pro_epmp.m_c_meter meter on obj.meter_id = meter.id
			INNER JOIN wj_pro_epmp.m_d_meter dm on dm.id = meter.id
			INNER join wj_pro_epmp.m_c_mp mp ON mp.id = meter.mp_id and mp.usage_type_code != '01'
			left join wj_pro_epmp.m_p_code psVoltCode on psVoltCode.code_type = 'psVoltCode'  and `value` = line.volt_code
			left join wj_pro_epmp.ac_org porg on porg.id = left(a.org_no,7)
			left join wj_pro_epmp.ac_org org on org.id = a.org_no
			left join wj_pro_epmp.m_p_code usageTypeCode on usageTypeCode.`code_type` = 'usageTypeCode' and usageTypeCode.`value` = mp.usage_type_code

			left join wj_pro_epmp.m_p_code tranModel on tranModel.`code_type` = 'tranModelNo' and tranModel.`value` = tran.model_no

			left join wj_pro_collect_data.p_a09_f001 f001 on f001.region = para.area_code  and f001.`local` = para.terminal_addr
			left join wj_pro_hbase.col_curve_count cu on cu.f_region = para.area_code and cu.f_local = para.terminal_addr and cu.f_pn = obj.coll_port

-- 			and cu.f_createDate IN ( '20260730','20260731' )	-- 日期
			and cu.f_createDate >= 20260828
			and cu.f_createDate <= 20260904


			and cu.f_type in ( 'currentA' ,'currentB','currentC','voltageA','voltageB','voltageC','activePowerA','activePowerB','activePowerC' ,'activePowerT','powerFactorA','powerFactorB','powerFactorC','powerFactorT' )

	where 	1=1

    and  org.id like '5100123%' -- 长宁



	and a.status_code<>'9'
	and mp.status_code in('01','02')
	and (
			( cp.cp_type_code in ("00") and  mp.usage_type_code != '01') -- 低压关口表
		or
			( cp.cp_type_code in ("01") ) -- 专变所有用户
	)

	;