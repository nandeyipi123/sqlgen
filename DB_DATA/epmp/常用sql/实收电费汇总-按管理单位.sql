select
	ifnull(ac.name,'合计') 单位,
	t.transactionsNumber 笔数,
	t.rcvedGold 实收资金,
	t.forwardDeduction 结转抵扣,
	t.endingDeposit 期末结余,
	t.prestoreDeduct 预购结转,
	t.thisMonthRcved 本月实收,
	t.rcvedElectric 实收电费,
	t.defaultGold 违约金,
	t.openingBalance 期初结余,
	t.thisPeriod 本期新增
from
	(
	select
		id orgNo,
		sum( IFNULL( rcvedGold, 0 ) ) rcvedGold,
		sum( IFNULL( transactionsNumber, 0 ) ) transactionsNumber,
		sum( IFNULL( prestoreDeduct, 0 ) ) prestoreDeduct,
		sum( IFNULL( thisMonthRcved, 0 ) ) thisMonthRcved,
		sum( IFNULL( prestoreDeduct, 0) + ifnull(thisMonthRcved, 0) ) as rcvedElectric,
		sum( IFNULL( defaultGold, 0 ) + IFNULL( thisPenalty, 0 )) defaultGold,
		sum( IFNULL( endingDeposit, 0 ) + IFNULL(thisMonthRcved, 0) + IFNULL( defaultGold, 0 ) + IFNULL( thisPenalty, 0 ) - IFNULL(rcvedGold, 0) + IFNULL(prestoreDeduct, 0)) as openingBalance,
		sum( IFNULL( thisPeriod, 0 ) - IFNULL( defaultGold, 0 )) thisPeriod,
		sum( IFNULL( prestoreDeduct, 0 ) + IFNULL( thisPenalty, 0 ) ) as forwardDeduction,
		sum( IFNULL(endingDeposit, 0 )) as endingDeposit
	from
		(                                   -- ★① 原来这里是 "( ("，去掉一个 '('
		select
			ao.id
		from
			ac_org ao
		where
			ao.id like '5100120%'
			and ao.type = '0') aa
	left join (
		select
			count(mapf.id) transactionsNumber,
			mapf.org_no,
			sum( IFNULL( mapf.rcv_amt, 0 ) ) rcvedGold
		from
			m_a_pay_flow mapf
		left join m_c_cons c on
			mapf.cons_no = c.cons_no
		where
			mapf.org_no like '5100120%'
				and c.org_no like '5100120%'
					and mapf.charge_date >= '2026-01-01'
					and mapf.charge_date <= '2026-10-29 23:59:59'
						and mapf.type_code not in ( '04', '13', '16', '23')
					group by
						mapf.org_no ) bb on
		aa.id = bb.org_no
	left join (
		select
			marf.org_no,
			sum( IFNULL( mar.this_rcved_amt, 0 )) prestoreDeduct,
			sum(IFNULL( mar.this_penalty, 0 )) thisPenalty
		from
			m_a_pay_flow marf
		left join m_a_rcved_flow mar on
			mar.charge_id = marf.id
		left join m_c_cons c on
			marf.cons_no = c.cons_no
		where
			marf.org_no like '5100120%'
				and c.org_no like '5100120%'
					and marf.charge_date >= '2026-01-01'
					and marf.charge_date <= '2026-10-29 23:59:59'
						and mar.rcvbl_ym >= '202501'
						and mar.rcvbl_ym <= '202512'
						and marf.type_code in ( '04', '13' )
					group by
						marf.org_no ) cc on
		aa.id = cc.org_no
	left join (
		select
			marf.org_no,
			SUM( IFNULL( mar.this_rcved_amt, 0 ) ) thisMonthRcved,
			sum( IFNULL( mar.this_penalty, 0 ) ) defaultGold
		from
			m_a_pay_flow marf
		left join m_a_rcved_flow mar on
			mar.charge_id = marf.id
		left join m_c_cons c on
			marf.cons_no = c.cons_no
		where
			marf.org_no like '5100120%'
				and c.org_no like '5100120%'
					and marf.charge_date >= '2026-01-01'
					and marf.charge_date <= '2026-10-29 23:59:59'
						and mar.rcvbl_ym >= '202501'
						and mar.rcvbl_ym <= '202512'
						and marf.type_code in ( '01', '02', '09' )
					group by
						marf.org_no ) dd on
		aa.id = dd.org_no
	left join (
		select
			a.org_no,
			ifnull( ( ifnull( a.prepay_bal, 0 ) - ( IFNULL( d.rcvAmt, 0 ) - ifnull( e.rcvedAmt, 0 ) ) ), 0 ) as endingDeposit
		from
			(
			select
				org_no,
				sum(prepay_bal) prepay_bal
			from
				m_a_acct_bal
			where
				org_no like '5100120%'
			group by
				org_no ) a
		left join (
			select
				b.org_no,
				ifnull( sum( ifnull( b.rcv_amt, 0 ) ), 0 ) rcvAmt
			from
				m_a_pay_flow b
			left join m_c_cons c on
				b.cons_no = c.cons_no
			where
				b.org_no like '5100120%'
					and c.org_no like '5100120%'
						and b.charge_date > '2026-10-29 23:59:59'
					group by
						b.org_no ) d on
			a.org_no = d.org_no
		left join (
			select
				c.org_no,
				ifnull( sum( ifnull( c.this_rcved_amt, 0 ) + ifnull( c.this_penalty, 0 ) ), 0 ) rcvedAmt
			from
				m_a_rcved_flow c
			left join m_c_cons d on
				c.cons_no = d.cons_no
			where
				c.org_no like '5100120%'
					and d.org_no like '5100120%'
						and c.rcved_date > '2026-10-29'
						and c.rcvbl_ym >= '202501'
						and c.rcvbl_ym <= '202512'
					group by
						c.org_no ) e on
			d.org_no = e.org_no ) ee on
		ee.org_no = aa.id
	left join (
		select
			orgNo,
			ifnull( this_charge, 0 ) - ( ifnull( rcved_charge, 0 ) - ifnull( prepay_amt, 0 ) ) thisPeriod
		from
			(
			select
				pf.org_no orgNo,
				ifnull( sum( ifnull( pf.rcv_amt, 0 ) ), 0 ) this_charge
			from
				m_a_pay_flow pf
			left join m_c_cons c on
				pf.cons_no = c.cons_no
			where
				pf.org_no like '5100120%'
					and c.org_no like '5100120%'
						and pf.charge_date >= '2026-01-01'
						and pf.charge_date <= '2026-10-29 23:59:59'
					group by
						pf.org_no ) ff
		left join (
			select
				f.org_no org_no,
				ifnull( sum( ifnull( e.this_rcved_amt, 0 ) ), 0 ) rcved_charge
			from
				m_a_pay_flow f
			inner join m_a_rcved_flow e on
				f.id = e.charge_id
			left join m_c_cons c on
				f.cons_no = c.cons_no
			where
				c.org_no like '5100120%'
					and f.org_no like '5100120%'
						and f.charge_date >= '2026-01-01'
						and f.charge_date <= '2026-10-29 23:59:59'
							and e.rcvbl_ym >= '202501'
							and e.rcvbl_ym <= '202512'
						group by
							f.org_no ) gg on
			ff.orgNo = gg.org_no
		left join (
			select
				pay.org_no,
				ifnull( sum( IFNULL( rcved.this_rcved_amt, 0 ) ), 0 ) prepay_amt
			from
				m_a_pay_flow pay
			inner join m_a_rcved_flow rcved on
				pay.id = rcved.charge_id
			left join m_c_cons c on
				pay.cons_no = c.cons_no
			where
				c.org_no like '5100120%'
					and pay.org_no like '5100120%'
						and pay.charge_date >= '2026-01-01'
						and pay.charge_date <= '2026-10-29 23:59:59'
							and rcved.rcvbl_ym >= '202501'
							and rcved.rcvbl_ym <= '202512'
							and pay.type_code in ( '04', '13' )
						group by
							pay.org_no ) hh on
			hh.org_no = ff.orgNo ) mm on
		mm.orgNo = aa.id
	group by
		id ) t
	left join ac_org ac on t.orgNo=ac.code


