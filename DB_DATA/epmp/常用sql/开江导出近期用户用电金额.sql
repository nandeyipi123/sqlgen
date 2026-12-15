select distinct o.name 供电单位,a.cons_no 户号,a.cons_name 户名,a.contract_cap 合同容量, a.run_cap 运行容量,b.social_credit_code 统一社会信用代码,身份证,a.elec_addr 用户地址,ifnull(a.ps_date,a.build_date) 首次供电时间,p2.name 用电账户状态,欠费金额,近两年违约次数,p1.name 用电类型
,近3个月月均用电金额,近6个月月均用电金额,近一年月均用电金额
,(case when ifnull(欠费金额,0)<>0 then '是' else '否' end) 当前是否欠费
from m_c_cons a
join ac_org o on a.org_no=o.id and o.id like '5100120%'
join m_c_cust b on b.id=a.cust_id
left join (select cons_id,group_concat(distinct cert_no) 身份证 from m_c_cons_cert_rela d join m_c_cert e on d.cert_id=e.id and ifnull(e.cert_type_code,'') in ('01') where e.org_no like '5100120%' group by cons_id) sfz on a.id=sfz.cons_id
left join (
select ecs.cons_id,ecs.cons_no
,round(sum(case when ecs.ym between DATE_FORMAT(DATE_SUB(DATE_FORMAT('20260901', '%Y%m%d'), INTERVAL 2 MONTH), '%Y%m') and 202609 then ecpa.t_amt else 0 end)/3,2) 近3个月月均用电金额
,round(sum(case when ecs.ym between DATE_FORMAT(DATE_SUB(DATE_FORMAT('20260901', '%Y%m%d'), INTERVAL 5 MONTH), '%Y%m') and 202609 then ecpa.t_amt else 0 end)/6,2) 近6个月月均用电金额
,round(sum(case when ecs.ym between DATE_FORMAT(DATE_SUB(DATE_FORMAT('20260901', '%Y%m%d'), INTERVAL 11 MONTH), '%Y%m') and 202609 then ecpa.t_amt else 0 end)/12,2) 近一年月均用电金额
from m_e_cons_snap_arc ecs
join m_e_cons_prc_amt_arc ecpa on ecs.id=ecpa.calc_id
where ecs.org_no like '5100120%' and ecs.ym between DATE_FORMAT(DATE_SUB(DATE_FORMAT('20260901', '%Y%m%d'), INTERVAL 11 MONTH), '%Y%m') and 202609
group by ecs.cons_id,ecs.cons_no
) df on df.cons_id=a.id and df.cons_no=a.cons_no
left join (
    select cons_no,sum(qfje) 欠费金额,sum(wycs) 近两年违约次数 from (
        select cons_no,sum(rcvbl_amt-rcved_amt) qfje,count(distinct (case when ifnull(rcvbl_penalty,0)<>0 and rcvbl_ym between DATE_FORMAT(DATE_SUB(DATE_FORMAT('20260901', '%Y%m%d'), INTERVAL 11 MONTH), '%Y%m') and 202609 then id end)) wycs
        from m_a_rcvbl_flow where org_no like '5100120%' and id not in (select id from m_a_rcvbl_flow_arc where org_no like '5100120%') group by cons_no
        union all
        select cons_no,sum(rcvbl_amt-rcved_amt) qfje,count(distinct (case when ifnull(rcvbl_penalty,0)<>0 and rcvbl_ym between DATE_FORMAT(DATE_SUB(DATE_FORMAT('20260901', '%Y%m%d'), INTERVAL 11 MONTH), '%Y%m') and 202609 then id end)) wycs
        from m_a_rcvbl_flow_arc where org_no like '5100120%' group by cons_no
    ) x group by cons_no
) qf on a.cons_no=qf.cons_no
left join m_p_code p1 on p1.code_type='elecTypeCode' and p1.value=a.elec_type_code
left join m_p_code p2 on p2.code_type='statusCode' and p2.value=a.status_code
where a.org_no like '5100120%'
order by a.cons_no
;