# 07 · 评测报告（自动生成）

- 生成时间：2026-11-12 15:51:36
- 评测集：`eval-questions-epmp.jsonl`，共 **30** 条
- 试跑档位：`AUTO（评测期间进程内锁定，不受前台/管理端改档位影响）`
- 大模型：请求 `deepseek-chat`，实际返回 `deepseek-chat`、`deepseek-flash`

**自动判定口径**（人工口径正确率需另看）：

- 可执行 = `execStatus == OK`
- 表命中 = SQL 实际用到的表包含 `expectTables` 全部表
- 字段命中 = SQL 文本包含 `expectFields` 全部字段
- 片段命中 = SQL 文本包含 `mustContain` 全部片段
- **一次成功** = 以上全满足且 `repairRounds == 0`
- **修复后成功** = 以上全满足（允许经过自动修复）

## 1. 总览

| 指标 | 数值 |
|---|---|
| 一次成功率 | 50.0%（15/30） |
| 修复后成功率 | 50.0%（15/30） |
| 可执行率 | 100.0% |
| 表命中率 | 53.3% |
| 字段命中率 | 76.7% |
| 片段命中率 | 70.0% |
| 平均耗时 | 2930 ms |
| 平均 tokens | 11926 |
| tokens 合计 | 输入 344770 / 输出 13021 |
| 成本合计（估算） | 0.793708 元 |

## 2. 分层结果

| 难度 | 条数 | 一次成功率 | 修复后成功率 | 可执行率 | 表命中率 | 字段命中率 | 片段命中率 | 平均耗时 | 平均 tokens |
|---|---|---|---|---|---|---|---|---|---|
| EASY | 10 | 90.0% | 90.0% | 100.0% | 100.0% | 90.0% | 90.0% | 1953 ms | 9937 |
| MEDIUM | 12 | 41.7% | 41.7% | 100.0% | 41.7% | 75.0% | 66.7% | 2783 ms | 11639 |
| HARD | 8 | 12.5% | 12.5% | 100.0% | 12.5% | 62.5% | 50.0% | 4370 ms | 14843 |

## 3. 逐条明细

| # | 难度 | 问题 | execStatus | 修复轮数 | 表 | 字段 | 片段 | 自动判定 | 耗时(ms) | tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | EASY | 达州电力集团下面有哪些供电单位？列出单位编号和名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1991 | 4465 |
| 2 | EASY | 查一下已经销户的客户户号和户名（状态为已销户） | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1945 | 12512 |
| 3 | EASY | 达州电力集团合同容量最大的前 20 个客户是谁？给出户号和合同容量 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1536 | 12997 |
| 4 | EASY | 查一下用电客户类型的计量点编号和名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2283 | 11793 |
| 5 | EASY | 查一下台区清单，给出台区编号和台区名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1434 | 6987 |
| 6 | EASY | 代码字典里“用电类别”都有哪些取值？列出代码值和名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1337 | 13307 |
| 7 | EASY | 达州电力集团 2026 年 10 月发行的结算电费合计是多少？ | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2407 | 9190 |
| 8 | EASY | 查一下设置了主户号的关联户，列出户号、户名和档案票据类型 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1603 | 5943 |
| 9 | EASY | 查一下户号 010225024179 的市场化类型和其他基本信息 | OK | 0 | ✅ | ❌ | ❌ | ❌ 未通过 | 3154 | 11388 |
| 10 | EASY | 查一下达州电力集团某个台区下面的计量点清单（计量点编号、名称） | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1848 | 10788 |
| 11 | MEDIUM | 按管理单位统计实收电费汇总，要包括收费笔数、实收资金、本月实收和违约金 | OK | 0 | ❌ | ❌ | ❌ | ❌ 未通过 | 2455 | 11320 |
| 12 | MEDIUM | 统计永安电力 2025 年 11-12 月每个账期的户数、电费和电量 | OK | 0 | ❌ | ❌ | ❌ | ❌ 未通过 | 2275 | 10428 |
| 13 | MEDIUM | 查一下某个主户号下关联户 2025 年逐月的电量和电费 | OK | 0 | ❌ | ✅ | ✅ | ❌ 未通过 | 2453 | 10123 |
| 14 | MEDIUM | 按行业类别统计达州电力集团 2023 年 12 月的电量和电费 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2428 | 10864 |
| 15 | MEDIUM | 查永安电力客户的城农网标志和票据类型，列出供电单位、户号、户名 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2072 | 13477 |
| 16 | MEDIUM | 查一下某户号当前的电费欠费、欠违约金、钱包余额和总欠费 | OK | 0 | ❌ | ✅ | ✅ | ❌ 未通过 | 2697 | 11572 |
| 17 | MEDIUM | 对比用户 2025 年 2-7 月的快照算费电价是否发生变化 | OK | 2 | ❌ | ❌ | ❌ | ❌ 未通过 | 7516 | 17654 |
| 18 | MEDIUM | 查合江电力 2025 年 2-7 月抄表电量连续为 0 的用户 | OK | 0 | ❌ | ✅ | ❌ | ❌ 未通过 | 2867 | 13280 |
| 19 | MEDIUM | 按县公司统计 2025 年 7 月发行的电量和电费 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1778 | 10241 |
| 20 | MEDIUM | 查一段时间的收费金额、预收金额，以及它们抵扣的电费账期 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2396 | 11181 |
| 21 | MEDIUM | 查用户的变压器信息和启用停用时间（含单位编码、用户编号、变压器容量） | OK | 0 | ❌ | ✅ | ✅ | ❌ 未通过 | 2649 | 8201 |
| 22 | MEDIUM | 查一下计量点级别为空的用户和计量点（供电所、户号、计量点编号） | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1821 | 11330 |
| 23 | HARD | 达州电力集团近一年（2025-11 至 2026-10）的欠费客户清单：要户号、户名、用电类别、欠费金额和近两年违约次数 | OK | 1 | ❌ | ✅ | ✅ | ❌ 未通过 | 9639 | 21005 |
| 24 | HARD | 查一下各关口计量点的信息：计量点编号、名称、所属线路台区、电能表出厂编号、倍率和最后抄表日期 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2659 | 10490 |
| 25 | HARD | 查永安电力某时间段的收费明细：户号、户名、台区、抄表段、收费员、收费金额、实收电费和违约金 | OK | 0 | ❌ | ✅ | ✅ | ❌ 未通过 | 3265 | 11117 |
| 26 | HARD | 导出日常档案：单位、抄表段、用户、状态、费控类型、用电分类、电价码、电能表倍率等 | OK | 1 | ❌ | ❌ | ❌ | ❌ 未通过 | 5210 | 24996 |
| 27 | HARD | 查欠费冻结用户明细：户号、户名、应收实收、欠费金额、抄表段、线路、台区、联系方式 | OK | 1 | ❌ | ❌ | ✅ | ❌ 未通过 | 6126 | 16327 |
| 28 | HARD | 按供电所统计用户钱包余额：预收余额减去已收未冲抵的预收金额 | OK | 0 | ❌ | ✅ | ❌ | ❌ 未通过 | 2777 | 13423 |
| 29 | HARD | 查开江电力 2025 年 10 月去除考核表后的线损明细用户电量 | OK | 0 | ❌ | ❌ | ❌ | ❌ 未通过 | 1901 | 13382 |
| 30 | HARD | 查永安电力分布式光伏/发电共用用户的档案信息：发电用户名称、并网日期、发电方式、上网关口计量点 | OK | 0 | ❌ | ✅ | ❌ | ❌ 未通过 | 3390 | 8010 |

## 4. 未通过明细（供调优定位）

### #9 EASY · 查一下户号 010225024179 的市场化类型和其他基本信息

- execStatus：`OK`，修复轮数：0
- 判定：表 ✅ / 字段 ❌ / 片段 ❌

```sql
SELECT a.cons_no AS 户号, a.cons_name AS 客户名称, CASE m.market_type WHEN '01' THEN '市场化直接交易用户' WHEN '02' THEN '市场化零售交易用户' ELSE m.market_type END AS 市场化类型, m.market_user_no AS 市场化客户编号, m.market_user_name AS 市场化客户名称, CASE m.belong_deal_center WHEN '01' THEN '山西交易中心' WHEN '02' THEN '北京交易中心' ELSE m.belong_deal_center END AS 所属交易中心, m.deal_center_no AS 交易中心编号, CASE m.deal_mode WHEN '01' THEN '输配模式' WHEN '02' THEN '价差模式' ELSE m.deal_mode END AS 交易模式, CASE m.status WHEN '0' THEN '已签订交易合同' WHEN '1' THEN '申请' WHEN '2' THEN '已注册' WHEN '9' THEN '注销' ELSE m.status END AS 市场化用户状态, CASE m.type_code WHEN '1' THEN '主体注册' WHEN '2' THEN '自然' ELSE m.type_code END AS 注册类型, m.social_credit_code AS 证件号码, m.volt_code AS 电压等级代码, m.cust_addr AS 市场化客户地址, m.telephone AS 联系电话, m.effect_ym AS 生效年月, m.expiry_ym AS 失效年月, m.region AS 所属地区 FROM m_c_cons a LEFT JOIN m_c_mp_info mp ON mp.cons_id = a.id LEFT JOIN m_c_market_userinfo m ON m.id = mp.market_user_id WHERE a.cons_no = '010225024179'
```

### #11 MEDIUM · 按管理单位统计实收电费汇总，要包括收费笔数、实收资金、本月实收和违约金

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ❌ / 片段 ❌

```sql
SELECT CASE p.org_no WHEN '5100150' THEN '达州电力集团有限公司' ELSE p.org_no END AS 管理单位, COUNT(p.id) AS 收费笔数, SUM(p.rcv_amt) AS 实收资金, SUM(CASE WHEN p.charge_ym = DATE_FORMAT(CURDATE(), '%Y%m') THEN p.rcv_amt ELSE 0 END) AS 本月实收, SUM(IFNULL(r.this_penalty, 0)) AS 实收违约金 FROM m_a_pay_flow p LEFT JOIN m_a_rcved_flow r ON r.charge_id = p.id WHERE p.charge_ym = DATE_FORMAT(CURDATE(), '%Y%m') GROUP BY p.org_no ORDER BY SUM(p.rcv_amt) DESC
```

### #12 MEDIUM · 统计永安电力 2025 年 11-12 月每个账期的户数、电费和电量

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ❌ / 片段 ❌

```sql
SELECT a.ym AS 账期, COUNT(DISTINCT a.cons_no) AS 户数, SUM(b.t_settle_pq) AS 电量, SUM(b.t_amt) AS 电费 FROM m_e_cons_snap_arc a JOIN m_e_cons_prc_amt_arc b ON a.id = b.calc_id JOIN ac_org o ON a.org_no = o.id WHERE a.ym BETWEEN '202511' AND '202512' AND o.name LIKE '%永安%' GROUP BY a.ym ORDER BY a.ym
```

### #13 MEDIUM · 查一下某个主户号下关联户 2025 年逐月的电量和电费

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ✅

```sql
SELECT DATE_FORMAT(STR_TO_DATE(CONCAT(a.ym,'01'),'%Y%m%d'),'%Y-%m') AS 账期, COUNT(DISTINCT a.cons_no) AS 关联户数, SUM(b.t_settle_pq) AS 结算电量, SUM(b.t_amt) AS 结算电费 FROM m_e_cons_snap_arc a JOIN m_e_cons_prc_amt_arc b ON a.id = b.calc_id JOIN m_c_cons c ON c.cons_no = a.cons_no WHERE c.tmp_pay_rela_no = '主户号' AND a.ym BETWEEN 202501 AND 202512 GROUP BY a.ym ORDER BY a.ym
```

### #16 MEDIUM · 查一下某户号当前的电费欠费、欠违约金、钱包余额和总欠费

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ✅

```sql
SELECT cons.cons_no AS 户号, cons.cons_name AS 户名, bal.prepay_bal AS 钱包余额, IFNULL(qf.电费欠费,0) AS 电费欠费, IFNULL(qf.欠违约金,0) AS 欠违约金, IFNULL(qf.电费欠费,0)+IFNULL(qf.欠违约金,0) AS 总欠费 FROM m_c_cons cons LEFT JOIN m_a_acct_bal bal ON bal.cons_no = cons.cons_no LEFT JOIN (SELECT cons_no, SUM(rcvbl_amt - rcved_amt) AS 电费欠费, SUM(rcvbl_penalty - rcved_penalty) AS 欠违约金 FROM (SELECT id, cons_no, rcvbl_amt, rcved_amt, rcvbl_penalty, rcved_penalty FROM m_a_rcvbl_flow WHERE cons_no = '010217000007' AND id NOT IN (SELECT id FROM m_a_rcvbl_flow_arc WHERE cons_no = '010217000007') UNION ALL SELECT id, cons_no, rcvbl_amt, rcved_amt, rcvbl_penalty, rcved_penalty FROM m_a_rcvbl_flow_arc WHERE cons_no = '010217000007') u GROUP BY cons_no) qf ON qf.cons_no = cons.cons_no WHERE cons.cons_no = '010217000007'
```

### #17 MEDIUM · 对比用户 2025 年 2-7 月的快照算费电价是否发生变化

- execStatus：`OK`，修复轮数：2
- 判定：表 ❌ / 字段 ❌ / 片段 ❌

```sql
SELECT a.sp_id AS 受电点ID, a.ym AS 账期, a.prc_code AS 电价码, a.elec_type_code AS 用电类别代码, a.ts_flag AS 是否执行峰谷, a.fe_flag AS 是否执行丰枯, a.pf_std_code AS 力率考核标准, a.reward_price AS 奖励单价, a.punish_price AS 惩罚单价 FROM m_e_consprc_snap_arc a WHERE a.ym BETWEEN 202502 AND 202507 ORDER BY a.sp_id, a.ym
```

### #18 MEDIUM · 查合江电力 2025 年 2-7 月抄表电量连续为 0 的用户

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ❌

```sql
SELECT a.cons_no AS 户号, a.cons_name AS 户名, a.org_no AS 单位编码, o.name AS 单位名称, COUNT(*) AS 连续零电量月数, MIN(a.ym) AS 起始账期, MAX(a.ym) AS 结束账期 FROM (SELECT s.cons_no, s.cons_name, s.org_no, s.ym, SUM(p.t_settle_pq) AS pq FROM m_e_cons_snap_arc s JOIN m_e_cons_prc_amt_arc p ON s.id = p.calc_id WHERE s.org_no LIKE '5100150%' AND s.ym BETWEEN '202502' AND '202507' GROUP BY s.cons_no, s.cons_name, s.org_no, s.ym) a LEFT JOIN ac_org o ON a.org_no = o.id WHERE a.pq = 0 GROUP BY a.cons_no, a.cons_name, a.org_no, o.name HAVING COUNT(*) = 6 ORDER BY a.cons_no
```

### #21 MEDIUM · 查用户的变压器信息和启用停用时间（含单位编码、用户编号、变压器容量）

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ✅

```sql
SELECT a.org_no AS 单位编码, o1.name AS 单位名称, a.cons_no AS 用户编号, a.cons_name AS 用户名称, t.tran_name AS 变压器名称, t.plate_cap AS 变压器容量, t.chg_remark AS 变压器状态, DATE_FORMAT(t.actual_start_date,'%Y-%m-%d') AS 实际启用时间, DATE_FORMAT(t.actual_stop_use_date,'%Y-%m-%d') AS 实际停用时间, t.plan_resume_date AS 计划恢复日期 FROM m_c_cons a JOIN ac_org o1 ON a.org_no = o1.id LEFT JOIN m_g_tran t ON a.id = t.cons_id WHERE a.org_no LIKE '5100150%' AND a.status_code <> '9' ORDER BY a.org_no, a.cons_no
```

### #23 HARD · 达州电力集团近一年（2025-11 至 2026-10）的欠费客户清单：要户号、户名、用电类别、欠费金额和近两年违约次数

- execStatus：`OK`，修复轮数：1
- 判定：表 ❌ / 字段 ✅ / 片段 ✅

```sql
SELECT c.cons_no AS 户号, c.cons_name AS 户名, CASE c.elec_type_code WHEN '100' THEN '大工业用电' WHEN '101' THEN '大工业中小化肥' WHEN '102' THEN '大工业其它优待' WHEN '200' THEN '居民生活用电' WHEN '201' THEN '乡村居民生活用电' WHEN '202' THEN '城镇居民生活用电' WHEN '203' THEN '中小学教学用电' WHEN '205' THEN '居民充电桩' WHEN '300' THEN '农业用电' WHEN '301' THEN '农业排灌' WHEN '302' THEN '贫困县农业排灌用电' WHEN '303' THEN '农业生产' WHEN '304' THEN '其他农业' WHEN '400' THEN '工商业用电' WHEN '401' THEN '非居民照明' WHEN '402' THEN '非工业' WHEN '403' THEN '普通工业' WHEN '404' THEN '普通工业中小化肥' WHEN '405' THEN '商业用电' WHEN '407' THEN '商用充电桩' WHEN '445' THEN '污水处理' WHEN '500' THEN '趸售' WHEN '507' THEN '售国网' WHEN '508' THEN '售南网' WHEN '509' THEN '售西昌电力' WHEN '510' THEN '售其他电力' WHEN '800' THEN '分布式能源' WHEN '801' THEN '光伏发电' WHEN '802' THEN '天然气三联供发电' WHEN '803' THEN '生物质发电' WHEN '804' THEN '风力发电' WHEN '805' THEN '地热发电' WHEN '806' THEN '海洋能发电' WHEN '807' THEN '资源综合利用发电（含煤矿瓦斯发电）' WHEN '808' THEN '光伏补贴' WHEN '809' THEN '虚拟电价' WHEN '900' THEN '其它用电' WHEN '902' THEN '抽水蓄能' WHEN '904' THEN '其他' WHEN '905' THEN '政策性交叉补贴' WHEN '9905' THEN '输配电价' WHEN '9906' THEN '上网电价' ELSE c.elec_type_code END AS 用电类别, ROUND(SUM(t.owe_amt), 2) AS 欠费金额, (SELECT COUNT(*) FROM (SELECT f.cons_no, f.rcvbl_ym FROM m_a_rcvbl_flow f WHERE f.cons_no = c.cons_no AND f.rcvbl_ym BETWEEN 202411 AND 202610 AND f.rcvbl_penalty - f.rcved_penalty > 0 AND f.id NOT IN (SELECT a.id FROM m_a_rcvbl_flow_arc a) UNION ALL SELECT a.cons_no, a.rcvbl_ym FROM m_a_rcvbl_flow_arc a WHERE a.cons_no = c.cons_no AND a.rcvbl_ym BETWEEN 202411 AND 202610 AND a.rcvbl_penalty - a.rcved_penalty > 0) p) AS 近两年违约次数 FROM m_c_cons c JOIN (SELECT cons_no, SUM(rcvbl_amt - rcved_amt) AS owe_amt FROM (SELECT f.cons_no, f.rcvbl_amt, f.rcved_amt FROM m_a_rcvbl_flow f WHERE f.rcvbl_ym BETWEEN 202511 AND 202610 AND f.id NOT IN (SELECT a.id FROM m_a_rcvbl_flow_arc a) UNION ALL SELECT a.cons_no, a.rcvbl_amt, a.rcved_amt FROM m_a_rcvbl_flow_arc a WHERE a.rcvbl_ym BETWEEN 202511 AND 202610) u GROUP BY cons_no HAVING SUM(rcvbl_amt - rcved_amt) > 0) t ON t.cons_no = c.cons_no WHERE c.org_no LIKE '5100150%' AND c.status_code <> '9' GROUP BY c.cons_no, c.cons_name, c.elec_type_code ORDER BY 欠费金额 DESC
```

### #25 HARD · 查永安电力某时间段的收费明细：户号、户名、台区、抄表段、收费员、收费金额、实收电费和违约金

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ✅

```sql
SELECT c.cons_no AS 户号, c.cons_name AS 户名, tg.tg_name AS 台区, s.name AS 抄表段, p.charge_emp_no AS 收费员, p.rcv_amt AS 收费金额, r.this_rcved_amt AS 实收电费, r.this_penalty AS 实收违约金 FROM m_a_pay_flow p JOIN m_c_cons c ON c.cons_no = p.cons_no LEFT JOIN m_a_rcved_flow r ON r.charge_id = p.id LEFT JOIN m_c_mp mp ON mp.cons_id = c.id LEFT JOIN m_g_tg tg ON tg.id = mp.tg_id LEFT JOIN m_r_sect s ON s.id = r.mr_sect_no WHERE p.charge_date >= '2026-01-01 00:00:00' AND p.charge_date < '2026-02-01 00:00:00' AND (c.cons_name LIKE '%永安%' OR tg.tg_name LIKE '%永安%' OR s.name LIKE '%永安%')
```

### #26 HARD · 导出日常档案：单位、抄表段、用户、状态、费控类型、用电分类、电价码、电能表倍率等

- execStatus：`OK`，修复轮数：1
- 判定：表 ❌ / 字段 ❌ / 片段 ❌

```sql
SELECT CASE a.org_no WHEN '5100150' THEN '达州电力集团有限公司' ELSE a.org_no END AS 供电单位, a.mr_sect_no AS 抄表段, a.cons_no AS 用户编号, a.cons_name AS 用户名称, CASE a.status_code WHEN '0' THEN '正常用电客户' WHEN '1' THEN '当前新装客户' WHEN '2' THEN '当前变更客户' WHEN '3' THEN '新增用户' WHEN '9' THEN '已销户客户' ELSE a.status_code END AS 用户状态, CASE a.ctl_mode WHEN '01' THEN '本地费控' WHEN '02' THEN '本地量控' WHEN '03' THEN '无' WHEN '04' THEN '中心费控' ELSE a.ctl_mode END AS 费控类型, CASE a.elec_type_code WHEN '100' THEN '大工业用电' WHEN '200' THEN '居民生活用电' WHEN '300' THEN '农业用电' WHEN '400' THEN '工商业用电' WHEN '405' THEN '商业用电' ELSE a.elec_type_code END AS 用电分类, a.elec_type_code AS 电价码, NULL AS 电能表倍率 FROM m_c_cons a WHERE a.org_no LIKE '5100150%'
```

### #27 HARD · 查欠费冻结用户明细：户号、户名、应收实收、欠费金额、抄表段、线路、台区、联系方式

- execStatus：`OK`，修复轮数：1
- 判定：表 ❌ / 字段 ❌ / 片段 ✅

```sql
SELECT c.cons_no AS 户号, c.cons_name AS 户名, IFNULL(t.rcvbl_amt,0) AS 应收电费, IFNULL(t.rcved_amt,0) AS 实收电费, IFNULL(t.rcvbl_amt,0)-IFNULL(t.rcved_amt,0) AS 欠费金额, t.mr_sect_no AS 抄表段, ln.line_name AS 线路, tg.tg_name AS 台区, NULL AS 联系方式 FROM (SELECT cons_no, mr_sect_no, SUM(rcvbl_amt) AS rcvbl_amt, SUM(rcved_amt) AS rcved_amt FROM (SELECT id, cons_no, mr_sect_no, rcvbl_amt, rcved_amt FROM m_a_rcvbl_flow WHERE id NOT IN (SELECT id FROM m_a_rcvbl_flow_arc) UNION ALL SELECT id, cons_no, mr_sect_no, rcvbl_amt, rcved_amt FROM m_a_rcvbl_flow_arc) u GROUP BY cons_no, mr_sect_no HAVING SUM(rcvbl_amt - rcved_amt) > 0) t JOIN m_c_cons c ON c.cons_no = t.cons_no LEFT JOIN m_c_mp mp ON mp.cons_id = c.id LEFT JOIN m_g_line ln ON ln.id = mp.line_id LEFT JOIN m_g_tg tg ON tg.id = mp.tg_id ORDER BY 欠费金额 DESC
```

### #28 HARD · 按供电所统计用户钱包余额：预收余额减去已收未冲抵的预收金额

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ❌

```sql
SELECT CASE a.org_no WHEN 'YC' THEN '城东供电所' ELSE a.org_no END AS 供电所, COUNT(DISTINCT a.cons_no) AS 用户数, SUM(a.prepay_bal) AS 预收余额合计, SUM(IFNULL(f.prepay_amt,0)) AS 已收预收金额合计, SUM(a.prepay_bal - IFNULL(f.prepay_amt,0)) AS 可用余额合计 FROM m_a_acct_bal a LEFT JOIN (SELECT cons_no, org_no, SUM(prepay_amt) AS prepay_amt FROM m_a_prepay_flow GROUP BY cons_no, org_no) f ON a.cons_no = f.cons_no AND a.org_no = f.org_no GROUP BY a.org_no ORDER BY 可用余额合计 DESC
```

### #29 HARD · 查开江电力 2025 年 10 月去除考核表后的线损明细用户电量

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ❌ / 片段 ❌

```sql
SELECT a.org_no AS 供电单位, a.elec_type_code AS 用电类别代码, a.prc_code AS 电价码, SUM(a.t_settle_pq) AS 结算电量 FROM m_e_cons_prc_amt_arc a WHERE a.ym = '202510' AND a.org_no = '开江电力' AND a.elec_type_code <> '000' GROUP BY a.org_no, a.elec_type_code, a.prc_code ORDER BY 结算电量 DESC
```

### #30 HARD · 查永安电力分布式光伏/发电共用用户的档案信息：发电用户名称、并网日期、发电方式、上网关口计量点

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ❌

```sql
SELECT a.gc_name AS 发电用户名称, DATE_FORMAT(a.gc_date,'%Y-%m-%d') AS 并网日期, CASE a.elec_gener_type WHEN '01' THEN '火力发电' WHEN '02' THEN '水力发电' WHEN '03' THEN '核能发电' WHEN '04' THEN '风力发电' WHEN '05' THEN '太阳能发电' WHEN '06' THEN '生物质能发电' WHEN '07' THEN '其他' ELSE a.elec_gener_type END AS 发电方式, mp.mp_no AS 上网关口计量点 FROM m_c_fc_gc a LEFT JOIN m_c_fc_gn b ON a.id = b.gc_id LEFT JOIN m_c_fc_gn_mp_rela gmr ON b.id = gmr.gn_id LEFT JOIN m_c_mp mp ON gmr.mp_id = mp.id WHERE a.org_no LIKE '5100102%' AND a.fc_cust_type = '2' AND a.gc_name LIKE '%永安%' ORDER BY a.gc_no
```

## 5. 结论与调优建议


> 注意：本报告是**自动口径**（SQL 能跑 + 表/字段/片段命中），不等于业务口径正确率；业务口径需人工逐条核对。
