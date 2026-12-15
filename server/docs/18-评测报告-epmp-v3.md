# 07 · 评测报告（自动生成）

- 生成时间：2026-11-12 16:04:08
- 评测集：`eval-questions-epmp.jsonl`，共 **30** 条
- 试跑档位：`AUTO（评测期间进程内锁定，不受前台/管理端改档位影响）`
- 大模型：请求 `deepseek-chat`，实际返回 `deepseek-flash`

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
| 一次成功率 | 53.3%（16/30） |
| 修复后成功率 | 56.7%（17/30） |
| 可执行率 | 96.7% |
| 表命中率 | 60.0% |
| 字段命中率 | 76.7% |
| 片段命中率 | 76.7% |
| 平均耗时 | 4551 ms |
| 平均 tokens | 12208 |
| tokens 合计 | 输入 351718 / 输出 14527 |
| 成本合计（估算） | 0.819652 元 |

## 2. 分层结果

| 难度 | 条数 | 一次成功率 | 修复后成功率 | 可执行率 | 表命中率 | 字段命中率 | 片段命中率 | 平均耗时 | 平均 tokens |
|---|---|---|---|---|---|---|---|---|---|
| EASY | 10 | 90.0% | 90.0% | 100.0% | 100.0% | 90.0% | 90.0% | 5787 ms | 10468 |
| MEDIUM | 12 | 41.7% | 41.7% | 91.7% | 41.7% | 75.0% | 75.0% | 3072 ms | 11390 |
| HARD | 8 | 25.0% | 37.5% | 100.0% | 37.5% | 62.5% | 62.5% | 5226 ms | 15609 |

## 3. 逐条明细

| # | 难度 | 问题 | execStatus | 修复轮数 | 表 | 字段 | 片段 | 自动判定 | 耗时(ms) | tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | EASY | 达州电力集团下面有哪些供电单位？列出单位编号和名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 35907 | 5048 |
| 2 | EASY | 查一下已经销户的客户户号和户名（状态为已销户） | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1843 | 13152 |
| 3 | EASY | 达州电力集团合同容量最大的前 20 个客户是谁？给出户号和合同容量 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2539 | 13465 |
| 4 | EASY | 查一下用电客户类型的计量点编号和名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2780 | 13114 |
| 5 | EASY | 查一下台区清单，给出台区编号和台区名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1942 | 8066 |
| 6 | EASY | 代码字典里“用电类别”都有哪些取值？列出代码值和名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1584 | 11700 |
| 7 | EASY | 达州电力集团 2026 年 10 月发行的结算电费合计是多少？ | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2009 | 9660 |
| 8 | EASY | 查一下设置了主户号的关联户，列出户号、户名和档案票据类型 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2360 | 7019 |
| 9 | EASY | 查一下户号 010225024179 的市场化类型和其他基本信息 | OK | 0 | ✅ | ❌ | ❌ | ❌ 未通过 | 4017 | 11555 |
| 10 | EASY | 查一下达州电力集团某个台区下面的计量点清单（计量点编号、名称） | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2896 | 11908 |
| 11 | MEDIUM | 按管理单位统计实收电费汇总，要包括收费笔数、实收资金、本月实收和违约金 | OK | 0 | ❌ | ✅ | ✅ | ❌ 未通过 | 2364 | 12330 |
| 12 | MEDIUM | 统计永安电力 2025 年 11-12 月每个账期的户数、电费和电量 | OK | 0 | ❌ | ❌ | ❌ | ❌ 未通过 | 2102 | 11394 |
| 13 | MEDIUM | 查一下某个主户号下关联户 2025 年逐月的电量和电费 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 4149 | 10398 |
| 14 | MEDIUM | 按行业类别统计达州电力集团 2023 年 12 月的电量和电费 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3128 | 11322 |
| 15 | MEDIUM | 查永安电力客户的城农网标志和票据类型，列出供电单位、户号、户名 | OK | 0 | ❌ | ❌ | ✅ | ❌ 未通过 | 2687 | 5977 |
| 16 | MEDIUM | 查一下某户号当前的电费欠费、欠违约金、钱包余额和总欠费 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 4995 | 12000 |
| 17 | MEDIUM | 对比用户 2025 年 2-7 月的快照算费电价是否发生变化 | - | 0 | ❌ | ❌ | ❌ | ❌ 未通过 | 4881 | 15326 |
| 18 | MEDIUM | 查合江电力 2025 年 2-7 月抄表电量连续为 0 的用户 | OK | 0 | ❌ | ✅ | ❌ | ❌ 未通过 | 2607 | 13624 |
| 19 | MEDIUM | 按县公司统计 2025 年 7 月发行的电量和电费 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2560 | 10537 |
| 20 | MEDIUM | 查一段时间的收费金额、预收金额，以及它们抵扣的电费账期 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2488 | 12242 |
| 21 | MEDIUM | 查用户的变压器信息和启用停用时间（含单位编码、用户编号、变压器容量） | OK | 0 | ❌ | ✅ | ✅ | ❌ 未通过 | 2334 | 9197 |
| 22 | MEDIUM | 查一下计量点级别为空的用户和计量点（供电所、户号、计量点编号） | OK | 0 | ❌ | ✅ | ✅ | ❌ 未通过 | 2576 | 12335 |
| 23 | HARD | 达州电力集团近一年（2025-11 至 2026-10）的欠费客户清单：要户号、户名、用电类别、欠费金额和近两年违约次数 | OK | 1 | ✅ | ✅ | ✅ | 🟡 修复后成功 | 8940 | 20592 |
| 24 | HARD | 查一下各关口计量点的信息：计量点编号、名称、所属线路台区、电能表出厂编号、倍率和最后抄表日期 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2389 | 11506 |
| 25 | HARD | 查永安电力某时间段的收费明细：户号、户名、台区、抄表段、收费员、收费金额、实收电费和违约金 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3181 | 11959 |
| 26 | HARD | 导出日常档案：单位、抄表段、用户、状态、费控类型、用电分类、电价码、电能表倍率等 | OK | 1 | ❌ | ❌ | ❌ | ❌ 未通过 | 5294 | 24574 |
| 27 | HARD | 查欠费冻结用户明细：户号、户名、应收实收、欠费金额、抄表段、线路、台区、联系方式 | OK | 1 | ❌ | ❌ | ✅ | ❌ 未通过 | 7374 | 16743 |
| 28 | HARD | 按供电所统计用户钱包余额：预收余额减去已收未冲抵的预收金额 | OK | 0 | ❌ | ✅ | ❌ | ❌ 未通过 | 4190 | 13395 |
| 29 | HARD | 查开江电力 2025 年 10 月去除考核表后的线损明细用户电量 | OK | 1 | ❌ | ❌ | ❌ | ❌ 未通过 | 7993 | 17113 |
| 30 | HARD | 查永安电力分布式光伏/发电共用用户的档案信息：发电用户名称、并网日期、发电方式、上网关口计量点 | OK | 0 | ❌ | ✅ | ✅ | ❌ 未通过 | 2449 | 8994 |

## 4. 未通过明细（供调优定位）

### #9 EASY · 查一下户号 010225024179 的市场化类型和其他基本信息

- execStatus：`OK`，修复轮数：0
- 判定：表 ✅ / 字段 ❌ / 片段 ❌

```sql
SELECT a.cons_no AS 户号, a.cons_name AS 客户名称, o.name AS 供电单位, CASE mu.market_type WHEN '01' THEN '市场化直接交易用户' WHEN '02' THEN '市场化零售交易用户' ELSE mu.market_type END AS 市场化类型, mu.market_user_no AS 市场化客户编号, mu.market_user_name AS 市场化客户名称, CASE mu.status WHEN '1' THEN '申请' WHEN '2' THEN '已注册' WHEN '0' THEN '已签订交易合同' WHEN '9' THEN '注销' ELSE mu.status END AS 市场化用户状态, CASE mu.deal_mode WHEN '01' THEN '输配模式' WHEN '02' THEN '价差模式' ELSE mu.deal_mode END AS 交易模式, CASE mu.belong_deal_center WHEN '01' THEN '山西交易中心' WHEN '02' THEN '北京交易中心' ELSE mu.belong_deal_center END AS 所属交易中心, mu.effect_ym AS 生效年月, mu.expiry_ym AS 失效年月, mu.volt_code AS 电压等级代码, mu.cust_addr AS 市场化客户地址, mu.telephone AS 联系电话 FROM m_c_cons a LEFT JOIN ac_org o ON a.org_no = o.id LEFT JOIN m_c_mp_info mp ON mp.cons_id = a.id LEFT JOIN m_c_market_userinfo mu ON mu.id = mp.market_user_id WHERE a.cons_no = '010225024179'
```

### #11 MEDIUM · 按管理单位统计实收电费汇总，要包括收费笔数、实收资金、本月实收和违约金

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ✅

```sql
SELECT o.name AS 管理单位, COUNT(DISTINCT p.id) AS 收费笔数, SUM(p.rcv_amt) AS 实收资金, SUM(CASE WHEN r.rcved_ym = 202610 THEN r.this_rcved_amt ELSE 0 END) AS 本月实收, SUM(r.this_penalty) AS 实收违约金 FROM m_a_rcved_flow r JOIN m_a_pay_flow p ON r.charge_id = p.id LEFT JOIN ac_org o ON r.org_no = o.id WHERE r.rcved_ym = 202610 GROUP BY r.org_no, o.name ORDER BY 实收资金 DESC
```

### #12 MEDIUM · 统计永安电力 2025 年 11-12 月每个账期的户数、电费和电量

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ❌ / 片段 ❌

```sql
SELECT a.ym AS 账期, COUNT(DISTINCT a.cons_no) AS 户数, SUM(b.t_settle_pq) AS 电量, SUM(b.t_amt) AS 电费 FROM m_e_cons_snap_arc a JOIN m_e_cons_prc_amt_arc b ON a.id = b.calc_id WHERE a.org_no LIKE '5100102%' AND a.ym BETWEEN '202511' AND '202512' GROUP BY a.ym ORDER BY a.ym
```

### #15 MEDIUM · 查永安电力客户的城农网标志和票据类型，列出供电单位、户号、户名

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ❌ / 片段 ✅

```sql
SELECT o.name AS 供电单位, c.cons_no AS 户号, c.cons_name AS 户名, CASE c.rural_cons_code WHEN '01' THEN '城镇' WHEN '02' THEN '农村' WHEN '04' THEN '市区' WHEN '05' THEN '中心城区' ELSE c.rural_cons_code END AS 城农网标志, CASE c.note_type_code WHEN '0101' THEN '普通大发票' WHEN '0102' THEN '普通小发票' WHEN '02' THEN '增值税专用电子发票' WHEN '03' THEN '收费凭据' WHEN '0301' THEN '预购暂存收据' WHEN '0302' THEN 'IC充值收据' WHEN '06' THEN '增值税普通电子发票' WHEN '07' THEN '结算单' WHEN '08' THEN '电费清单' WHEN '09' THEN '数电专用发票' WHEN '10' THEN '数电普通发票' ELSE c.note_type_code END AS 票据类型 FROM m_e_cons_snap_arc c LEFT JOIN ac_org o ON o.id = c.org_no WHERE c.org_no LIKE '5100102%'
```

### #17 MEDIUM · 对比用户 2025 年 2-7 月的快照算费电价是否发生变化

- execStatus：`None`，修复轮数：0
- 报错：`生成的 SQL 未通过校验：字段 m_e_consprc_snap_arc.cons_id 不存在（m_e_consprc_snap_arc 的可用字段：actual_pf、calc_id、chg_date、create_time、create_user、data_src、elec_type_code、fe_flag、fix_pf、id、org_no、pf_apq），请换个说法或补充条件`
- 判定：表 ❌ / 字段 ❌ / 片段 ❌

```sql
-- 无 SQL
```

### #18 MEDIUM · 查合江电力 2025 年 2-7 月抄表电量连续为 0 的用户

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ❌

```sql
SELECT a.cons_no AS 用户编号, a.cons_name AS 用户名称, o.name AS 供电单位, COUNT(DISTINCT a.ym) AS 连续零电量月数, GROUP_CONCAT(DISTINCT a.ym ORDER BY a.ym) AS 零电量账期 FROM m_e_cons_snap_arc a JOIN m_e_cons_prc_amt_arc b ON a.id = b.calc_id LEFT JOIN ac_org o ON LEFT(a.org_no, 7) = o.id WHERE a.ym BETWEEN '202502' AND '202507' AND a.org_no LIKE '5100108%' GROUP BY a.cons_no, a.cons_name, o.name HAVING SUM(b.t_settle_pq) = 0 AND COUNT(DISTINCT a.ym) = 6
```

### #21 MEDIUM · 查用户的变压器信息和启用停用时间（含单位编码、用户编号、变压器容量）

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ✅

```sql
SELECT a.org_no AS 单位编码, o.name AS 单位名称, a.cons_no AS 用户编号, a.cons_name AS 用户名称, t.tran_name AS 变压器名称, t.plate_cap AS 变压器容量, DATE_FORMAT(t.actual_start_date,'%Y-%m-%d') AS 实际启用时间, DATE_FORMAT(t.actual_stop_use_date,'%Y-%m-%d') AS 实际停用时间, t.plan_resume_date AS 计划恢复日期, CASE t.run_status_code WHEN '01' THEN '运行' WHEN '02' THEN '停用' WHEN '03' THEN '拆除' WHEN '04' THEN '未投运' ELSE t.run_status_code END AS 运行状态 FROM m_c_cons a JOIN ac_org o ON a.org_no = o.id JOIN m_g_tran t ON a.id = t.cons_id WHERE a.status_code <> '9' ORDER BY a.org_no, a.cons_no
```

### #22 MEDIUM · 查一下计量点级别为空的用户和计量点（供电所、户号、计量点编号）

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ✅

```sql
SELECT o.name AS 供电所, a.cons_no AS 户号, mp.mp_no AS 计量点编号 FROM m_c_mp mp JOIN m_c_cons a ON mp.cons_id = a.id JOIN ac_org o ON mp.org_no = o.id WHERE mp.mp_level IS NULL AND mp.type_code = '01' ORDER BY o.name, a.cons_no, mp.mp_no
```

### #26 HARD · 导出日常档案：单位、抄表段、用户、状态、费控类型、用电分类、电价码、电能表倍率等

- execStatus：`OK`，修复轮数：1
- 判定：表 ❌ / 字段 ❌ / 片段 ❌

```sql
SELECT o.name AS 供电单位, c.mr_sect_no AS 抄表段, c.cons_no AS 用户编号, c.cons_name AS 用户名称, CASE c.status_code WHEN '0' THEN '正常用电客户' WHEN '1' THEN '当前新装客户' WHEN '2' THEN '当前变更客户' WHEN '3' THEN '新增用户' WHEN '9' THEN '已销户客户' ELSE c.status_code END AS 客户状态, CASE c.ctl_mode WHEN '01' THEN '本地费控' WHEN '02' THEN '本地量控' WHEN '03' THEN '无' WHEN '04' THEN '中心费控' ELSE c.ctl_mode END AS 费控类型, CASE c.elec_type_code WHEN '100' THEN '大工业用电' WHEN '200' THEN '居民生活用电' WHEN '300' THEN '农业用电' WHEN '400' THEN '工商业用电' WHEN '500' THEN '趸售' WHEN '900' THEN '其它用电' ELSE c.elec_type_code END AS 用电分类, c.elec_type_code AS 电价码, m.ap_tl_value AS 电能表倍率 FROM m_c_cons c LEFT JOIN ac_org o ON c.org_no = o.id LEFT JOIN m_c_mp m ON m.cons_id = c.id
```

### #27 HARD · 查欠费冻结用户明细：户号、户名、应收实收、欠费金额、抄表段、线路、台区、联系方式

- execStatus：`OK`，修复轮数：1
- 判定：表 ❌ / 字段 ❌ / 片段 ✅

```sql
SELECT c.cons_no AS 户号, c.cons_name AS 户名, IFNULL(t.rcvbl_amt,0) AS 应收电费, IFNULL(t.rcved_amt,0) AS 实收电费, IFNULL(t.rcvbl_amt,0)-IFNULL(t.rcved_amt,0) AS 欠费金额, t.mr_sect_no AS 抄表段, ln.line_name AS 线路, tg.tg_name AS 台区, NULL AS 联系方式 FROM (SELECT cons_no, mr_sect_no, SUM(rcvbl_amt) AS rcvbl_amt, SUM(rcved_amt) AS rcved_amt FROM (SELECT id, cons_no, mr_sect_no, rcvbl_amt, rcved_amt FROM m_a_rcvbl_flow WHERE id NOT IN (SELECT id FROM m_a_rcvbl_flow_arc) UNION ALL SELECT id, cons_no, mr_sect_no, rcvbl_amt, rcved_amt FROM m_a_rcvbl_flow_arc) u GROUP BY cons_no, mr_sect_no HAVING SUM(rcvbl_amt - rcved_amt) > 0) t JOIN m_c_cons c ON c.cons_no = t.cons_no LEFT JOIN m_c_mp mp ON mp.cons_id = c.id LEFT JOIN m_g_tg tg ON tg.id = mp.tg_id LEFT JOIN m_g_line ln ON ln.id = mp.line_id
```

### #28 HARD · 按供电所统计用户钱包余额：预收余额减去已收未冲抵的预收金额

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ❌

```sql
SELECT CASE b.org_no WHEN '510010217' THEN '潼川供电所' WHEN '510010218' THEN '芦溪供电所' WHEN '510010219' THEN '花园供电所' WHEN '510010220' THEN '西平供电所' WHEN '510010221' THEN '刘营供电所' WHEN '510010222' THEN '古井供电所' WHEN '510010223' THEN '塔山供电所' WHEN '510010224' THEN '富顺供电所' WHEN '510010225' THEN '新生供电所' WHEN '510010226' THEN '观桥供电所' WHEN '510010227' THEN '景福供电所' WHEN '510010228' THEN '金石供电所' WHEN '510010233' THEN '北坝供电所' WHEN '510010514' THEN '球溪供电所' WHEN '510010515' THEN '龙江供电所' WHEN '510010517' THEN '太平供电所' WHEN '510010518' THEN '孟塘供电所' WHEN '510011034' THEN '后苏供电所' WHEN '510011035' THEN '大九供电所' WHEN '510011036' THEN '洪瓦供电所' WHEN '510011039' THEN '候布供电所' WHEN '510011040' THEN '苏洛供电所' WHEN '510011041' THEN '九口供电所' WHEN '510011042' THEN '大桥供电所' WHEN '510011043' THEN '柳洪供电所' WHEN '510011044' THEN '峨曲古供电所' WHEN '510011046' THEN '瓦侯110供电所' WHEN '510011047' THEN '拉木阿觉供电所' WHEN '510011050' THEN '龙门供电所' WHEN '510011051' THEN '拉柳供电所' WHEN '510011052' THEN '峨龙供电所' WHEN '510010918' THEN '城区农电所' WHEN '510012213' THEN '贵福供电所' ELSE b.org_no END AS 供电所, COUNT(DISTINCT b.cons_no) AS 用户数, SUM(b.prepay_bal) AS 预收余额合计, SUM(IFNULL(f.已收未冲抵预收金额,0)) AS 已收未冲抵预收金额合计, SUM(b.prepay_bal) - SUM(IFNULL(f.已收未冲抵预收金额,0)) AS 钱包余额 FROM m_a_acct_bal b LEFT JOIN (SELECT cons_no, org_no, SUM(prepay_amt) AS 已收未冲抵预收金额 FROM m_a_prepay_flow GROUP BY cons_no, org_no) f ON f.cons_no = b.cons_no AND f.org_no = b.org_no GROUP BY b.org_no ORDER BY 钱包余额 DESC
```

### #29 HARD · 查开江电力 2025 年 10 月去除考核表后的线损明细用户电量

- execStatus：`OK`，修复轮数：1
- 判定：表 ❌ / 字段 ❌ / 片段 ❌

```sql
SELECT a.org_no AS 供电单位编码, o.name AS 供电单位名称, a.ym AS 账期, a.calc_id AS 电费标识, a.prc_code AS 电价码, CASE a.elec_type_code WHEN '000' THEN '考核' WHEN '100' THEN '大工业用电' WHEN '101' THEN '大工业中小化肥' WHEN '102' THEN '大工业其它优待' WHEN '200' THEN '居民生活用电' WHEN '201' THEN '乡村居民生活用电' WHEN '202' THEN '城镇居民生活用电' WHEN '203' THEN '中小学教学用电' WHEN '205' THEN '居民充电桩' WHEN '300' THEN '农业用电' WHEN '301' THEN '农业排灌' WHEN '302' THEN '贫困县农业排灌用电' WHEN '303' THEN '农业生产' WHEN '304' THEN '其他农业' WHEN '400' THEN '工商业用电' WHEN '401' THEN '非居民照明' WHEN '402' THEN '非工业' WHEN '403' THEN '普通工业' WHEN '404' THEN '普通工业中小化肥' WHEN '405' THEN '商业用电' WHEN '407' THEN '商用充电桩' WHEN '445' THEN '污水处理' WHEN '500' THEN '趸售' WHEN '507' THEN '售国网' WHEN '508' THEN '售南网' WHEN '509' THEN '售西昌电力' WHEN '510' THEN '售其他电力' WHEN '800' THEN '分布式能源' WHEN '801' THEN '光伏发电' WHEN '802' THEN '天然气三联供发电' WHEN '803' THEN '生物质发电' WHEN '804' THEN '风力发电' WHEN '805' THEN '地热发电' WHEN '806' THEN '海洋能发电' WHEN '807' THEN '资源综合利用发电（含煤矿瓦斯发电）' WHEN '808' THEN '光伏补贴' WHEN '809' THEN '虚拟电价' WHEN '900' THEN '其它用电' WHEN '902' THEN '抽水蓄能' WHEN '904' THEN '其他' WHEN '905' THEN '政策性交叉补贴' WHEN '9905' THEN '输配电价' WHEN '9906' THEN '上网电价' ELSE a.elec_type_code END AS 用电类别, SUM(a.t_settle_pq) AS 结算电量 FROM m_e_cons_prc_amt_arc a LEFT JOIN ac_org o ON o.code = a.org_no WHERE a.org_no LIKE '5100120%' AND a.ym = '202510' AND a.elec_type_code <> '000' GROUP BY a.org_no, o.name, a.ym, a.calc_id, a.prc_code, a.elec_type_code ORDER BY a.calc_id
```

### #30 HARD · 查永安电力分布式光伏/发电共用用户的档案信息：发电用户名称、并网日期、发电方式、上网关口计量点

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ✅

```sql
SELECT a.gc_name AS 发电用户名称, DATE_FORMAT(a.gc_date,'%Y-%m-%d') AS 并网日期, p4.name AS 发电方式, mp.mp_no AS 上网关口计量点 FROM m_c_fc_gc a JOIN ac_org o ON a.org_no = o.id LEFT JOIN m_c_fc_gn b ON a.id = b.gc_id LEFT JOIN m_c_fc_gn_mp_rela gmr ON b.id = gmr.gn_id LEFT JOIN m_c_mp mp ON gmr.mp_id = mp.id LEFT JOIN m_p_code p4 ON p4.code_type = 'gcTypeCode' AND p4.value = a.elec_gener_type WHERE a.org_no LIKE '5100102%' AND a.fc_cust_type = '2' ORDER BY a.org_no, a.gc_no
```

## 5. 结论与调优建议

- **修复贡献明显**：一次成功率低于修复后成功率，说明模型首轮不稳定，可考虑提高范例库覆盖或把失败模式写进 GENERATE 规则。

> 注意：本报告是**自动口径**（SQL 能跑 + 表/字段/片段命中），不等于业务口径正确率；业务口径需人工逐条核对。
