# 切账期之后才能用这个sql查询，要不查询是没有数据的

select *from (
(SELECT
    CONCAT(mcc.cons_no, '(', mcc.cons_name, ')') AS `用户`,
    p3.name AS `电压等级`,
    p2.name AS `电价模式`,
    mrtss.settle_pq AS `结算电量`,
    mrtss.prc_code AS `电价码`,
    (
        SELECT cat_prc_abbr
        FROM m_e_cat_prc prc
        WHERE prc.para_vn = mrtss.para_vn
          AND prc.prc_code = mrtss.prc_code
        LIMIT 1
    ) AS `电价名称`,
   	p1.name AS `用电类别`,
    mrtss.spike_price AS `尖电价`,
    mrtss.spike_pq AS `尖电量`,
    mrtss.spike_amt AS `尖电费`,
    mrtss.spike_diff_price AS `尖价差`,
    mrtss.spike_profit_and_loss AS `尖损益`,
    mrtss.peak_price AS `峰电价`,
    mrtss.peak_pq AS `峰电量`,
    mrtss.peak_amt AS `峰电费`,
    mrtss.peak_diff_price AS `峰价差`,
    mrtss.peak_profit_and_loss AS `峰损益`,
    mrtss.flat_price AS `平电价`,
    mrtss.flat_pq AS `平电量`,
    mrtss.flat_amt AS `平电费`,
    mrtss.flat_diff_price AS `平价差`,
    mrtss.flat_profit_and_loss AS `平损益`,
    mrtss.valley_price AS `谷电价`,
    mrtss.valley_pq AS `谷电量`,
    mrtss.valley_amt AS `谷电费`,
    mrtss.valley_diff_price AS `谷价差`,
    mrtss.valley_profit_and_loss AS `谷损益`,
    mrtss.subtotal_amt AS `电费小计`,
    mrtss.total_base_amt AS `基本电费`,
    mrtss.total_pfadj_amt AS `力调电费`,
    mrtss.total_pl_amt AS `代征电费`,
    mrtss.total_settle_amt AS `结算电费`,
    mrtss.total_profit_and_loss AS `损益合计`
    from
        m_rt_time_sharing_statistics mrtss
        left join m_c_cons mcc on mrtss.cons_no = mcc.cons_no
        left join m_p_code p1 on p1.code_type='elecTypeCode' and mrtss.elec_type_code=p1.value
        left join m_p_code p2 on p2.code_type='elePriceModel' and mrtss.elec_price_model=p2.value
        left join m_p_code p3 on p3.code_type='prcVoltCode' and mrtss.volt_code=p3.value
        where
             mrtss.ym='202608'
             and mrtss.org_no in (SELECT a.id FROM  ac_org a WHERE  a.id_path LIKE ( SELECT CONCAT(ao.id_path, '%') FROM ac_org ao WHERE ao.id = '5100120' ))
         order by mcc.cons_no ASC
             )
union all

select
        (case
            when mrtss.elec_price_model='1' then '分时电价小计'
            when mrtss.elec_price_model='2' then '平均电价模式小计'
            when mrtss.elec_price_model='4' then '工商业分时电价小计'
            when mrtss.elec_price_model='5' then '居民分时电价小计'
            when mrtss.elec_price_model='6' then '农业分时电价小计'
            else '合计' end ) `用户` ,
    ''`电压等级`,
            ''`电价模式`,
            SUM(IFNULL(mrtss.settle_pq, 0)) AS `结算电量`,
            ''`电价码`,
            ''`电价名称`,
            ''`用电类别`,
            ''`尖电价`,
    SUM(IFNULL(mrtss.spike_pq, 0)) AS `尖电量`,
    SUM(IFNULL(mrtss.spike_amt, 0)) AS `尖电费`,
    ''`尖价差`,
    SUM(IFNULL(mrtss.spike_profit_and_loss, 0)) AS `尖损益`,
    ''`峰电价`,
    SUM(IFNULL(mrtss.peak_pq, 0)) AS `峰电量`,
    SUM(IFNULL(mrtss.peak_amt, 0)) AS `峰电费`,
    ''`峰价差`,
    SUM(IFNULL(mrtss.peak_profit_and_loss, 0)) AS `峰损益`,
    ''`平电价`,
    SUM(IFNULL(mrtss.flat_pq, 0)) AS `平电量`,
    SUM(IFNULL(mrtss.flat_amt, 0)) AS `平电费`,
    ''`平价差`,
    SUM(IFNULL(mrtss.flat_profit_and_loss, 0)) AS `平损益`,
     ''`谷电价`,
    SUM(IFNULL(mrtss.valley_pq, 0)) AS `谷电量`,
    SUM(IFNULL(mrtss.valley_amt, 0)) AS `谷电费`,
    ''`谷价差`,
    SUM(IFNULL(mrtss.valley_profit_and_loss, 0)) AS `谷损益`,
    SUM(IFNULL(mrtss.subtotal_amt, 0)) AS `电费小计`,
    SUM(IFNULL(mrtss.total_base_amt, 0)) AS `基本电费`,
    SUM(IFNULL(mrtss.total_pfadj_amt, 0)) AS `力调电费`,
    SUM(IFNULL(mrtss.total_pl_amt, 0)) AS `代征电费`,
    SUM(IFNULL(mrtss.total_settle_amt, 0)) AS `结算电费`,
    SUM(IFNULL(mrtss.total_profit_and_loss, 0)) AS `损益合计`
        from
        m_rt_time_sharing_statistics mrtss
        where
            mrtss.ym='202608'
             and mrtss.org_no in (SELECT a.id FROM  ac_org a WHERE  a.id_path LIKE ( SELECT CONCAT(ao.id_path, '%') FROM ac_org ao WHERE ao.id = '5100120' ))
         group by mrtss.elec_price_model

union all

select
       '居民充电桩小计' `用户` ,
      ''`电压等级`,
   ''`电价模式`,
        SUM(IFNULL(mrtss.settle_pq, 0)) AS `结算电量`,
        ''`电价码`,
        ''`电价名称`,
            ''`用电类别`,
            ''`尖电价`,
    SUM(IFNULL(mrtss.spike_pq, 0)) AS `尖电量`,
    SUM(IFNULL(mrtss.spike_amt, 0)) AS `尖电费`,
    ''`尖价差`,
    SUM(IFNULL(mrtss.spike_profit_and_loss, 0)) AS `尖损益`,
    ''`峰电价`,
    SUM(IFNULL(mrtss.peak_pq, 0)) AS `峰电量`,
    SUM(IFNULL(mrtss.peak_amt, 0)) AS `峰电费`,
    ''`峰价差`,
    SUM(IFNULL(mrtss.peak_profit_and_loss, 0)) AS `峰损益`,
    ''`平电价`,
    SUM(IFNULL(mrtss.flat_pq, 0)) AS `平电量`,
    SUM(IFNULL(mrtss.flat_amt, 0)) AS `平电费`,
    ''`平价差`,
    SUM(IFNULL(mrtss.flat_profit_and_loss, 0)) AS `平损益`,
     ''`谷电价`,
    SUM(IFNULL(mrtss.valley_pq, 0)) AS `谷电量`,
    SUM(IFNULL(mrtss.valley_amt, 0)) AS `谷电费`,
    ''`谷价差`,
    SUM(IFNULL(mrtss.valley_profit_and_loss, 0)) AS `谷损益`,
    SUM(IFNULL(mrtss.subtotal_amt, 0)) AS `电费小计`,
    SUM(IFNULL(mrtss.total_base_amt, 0)) AS `基本电费`,
    SUM(IFNULL(mrtss.total_pfadj_amt, 0)) AS `力调电费`,
    SUM(IFNULL(mrtss.total_pl_amt, 0)) AS `代征电费`,
    SUM(IFNULL(mrtss.total_settle_amt, 0)) AS `结算电费`,
    SUM(IFNULL(mrtss.total_profit_and_loss, 0)) AS `损益合计`
        from
        m_rt_time_sharing_statistics mrtss
        where
            mrtss.ym='202608'
             and mrtss.org_no in (SELECT a.id FROM  ac_org a WHERE  a.id_path LIKE ( SELECT CONCAT(ao.id_path, '%') FROM ac_org ao WHERE ao.id = '5100120' ))
            and mrtss.elec_type_code='205'
union all
select
        '合计' `用户` ,
    ''`电压等级`,
            ''`电价模式`,
            SUM(IFNULL(mrtss.settle_pq, 0)) AS `结算电量`,
            ''`电价码`,
            ''`电价名称`,
            ''`用电类别`,
            ''`尖电价`,
    SUM(IFNULL(mrtss.spike_pq, 0)) AS `尖电量`,
    SUM(IFNULL(mrtss.spike_amt, 0)) AS `尖电费`,
    ''`尖价差`,
    SUM(IFNULL(mrtss.spike_profit_and_loss, 0)) AS `尖损益`,
    ''`峰电价`,
    SUM(IFNULL(mrtss.peak_pq, 0)) AS `峰电量`,
    SUM(IFNULL(mrtss.peak_amt, 0)) AS `峰电费`,
    ''`峰价差`,
    SUM(IFNULL(mrtss.peak_profit_and_loss, 0)) AS `峰损益`,
    ''`平电价`,
    SUM(IFNULL(mrtss.flat_pq, 0)) AS `平电量`,
    SUM(IFNULL(mrtss.flat_amt, 0)) AS `平电费`,
    ''`平价差`,
    SUM(IFNULL(mrtss.flat_profit_and_loss, 0)) AS `平损益`,
     ''`谷电价`,
    SUM(IFNULL(mrtss.valley_pq, 0)) AS `谷电量`,
    SUM(IFNULL(mrtss.valley_amt, 0)) AS `谷电费`,
    ''`谷价差`,
    SUM(IFNULL(mrtss.valley_profit_and_loss, 0)) AS `谷损益`,
    SUM(IFNULL(mrtss.subtotal_amt, 0)) AS `电费小计`,
    SUM(IFNULL(mrtss.total_base_amt, 0)) AS `基本电费`,
    SUM(IFNULL(mrtss.total_pfadj_amt, 0)) AS `力调电费`,
    SUM(IFNULL(mrtss.total_pl_amt, 0)) AS `代征电费`,
    SUM(IFNULL(mrtss.total_settle_amt, 0)) AS `结算电费`,
    SUM(IFNULL(mrtss.total_profit_and_loss, 0)) AS `损益合计`
        from
        m_rt_time_sharing_statistics mrtss
        where
            mrtss.ym='202608'
             and mrtss.org_no in (SELECT a.id FROM  ac_org a WHERE  a.id_path LIKE ( SELECT CONCAT(ao.id_path, '%') FROM ac_org ao WHERE ao.id = '5100120' ))

)aaa
