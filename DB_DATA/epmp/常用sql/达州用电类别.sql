select a.org_no 单位编码,o.`name` 单位名称,a.cons_no 户号,a.cons_name 户名,p3.`name` 城农网标志
,p2.`name` `用电类别`,b.prc_code 电价编码,c.cat_prc_name 电价名称
,sum(b.t_settle_pq) 电量,sum(t_amt) 电费
from m_e_cons_snap_arc a
join m_e_cons_prc_amt_arc b on a.id=b.calc_id
join ac_org o on a.org_no=o.id
left join m_e_cat_prc c on b.para_vn=c.para_vn and b.prc_code=c.prc_code
left join m_p_code p1 on p1.code_type='tradeCode' and p1.`value`=a.trade_type_code
left join m_p_code p2 on p2.code_type='elecTypeCode' and p2.`value`=b.elec_type_code
left join m_p_code p3 on p3.code_type='ruralConsCode' and p3.`value`=a.rural_cons_code
where a.org_no like '5100150%'
and a.ym=202610
group by a.cons_no,b.prc_code
;