# 07 · 评测报告（自动生成）

- 生成时间：2026-11-12 16:28:14
- 评测集：`eval-questions-epmp.jsonl`，共 **30** 条
- 试跑档位：`AUTO（评测期间进程内锁定，不受前台/管理端改档位影响）`
- 大模型：请求 `deepseek-chat`，实际返回 `deepseek-flash`、`deepseek-chat`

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
| 一次成功率 | 90.0%（27/30） |
| 修复后成功率 | 90.0%（27/30） |
| 可执行率 | 100.0% |
| 表命中率 | 93.3% |
| 字段命中率 | 96.7% |
| 片段命中率 | 93.3% |
| 平均耗时 | 3441 ms |
| 平均 tokens | 13536 |
| tokens 合计 | 输入 392885 / 输出 13216 |
| 成本合计（估算） | 0.891498 元 |

## 2. 分层结果

| 难度 | 条数 | 一次成功率 | 修复后成功率 | 可执行率 | 表命中率 | 字段命中率 | 片段命中率 | 平均耗时 | 平均 tokens |
|---|---|---|---|---|---|---|---|---|---|
| EASY | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 3710 ms | 13691 |
| MEDIUM | 12 | 83.3% | 83.3% | 100.0% | 91.7% | 91.7% | 83.3% | 3270 ms | 12783 |
| HARD | 8 | 87.5% | 87.5% | 100.0% | 87.5% | 100.0% | 100.0% | 3361 ms | 14472 |

## 3. 逐条明细

| # | 难度 | 问题 | execStatus | 修复轮数 | 表 | 字段 | 片段 | 自动判定 | 耗时(ms) | tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | EASY | 达州电力集团下面有哪些供电单位？列出单位编号和名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 18836 | 14154 |
| 2 | EASY | 查一下已经销户的客户户号和户名（状态为已销户） | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1598 | 17636 |
| 3 | EASY | 达州电力集团合同容量最大的前 20 个客户是谁？给出户号和合同容量 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1708 | 14411 |
| 4 | EASY | 查一下用电客户类型的计量点编号和名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3085 | 18167 |
| 5 | EASY | 查一下台区清单，给出台区编号和台区名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1361 | 17125 |
| 6 | EASY | 代码字典里“用电类别”都有哪些取值？列出代码值和名称 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1598 | 15758 |
| 7 | EASY | 达州电力集团 2026 年 10 月发行的结算电费合计是多少？ | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2131 | 7103 |
| 8 | EASY | 查一下设置了主户号的关联户，列出户号、户名和档案票据类型 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3215 | 15692 |
| 9 | EASY | 查一下户号 010225024179 的市场化类型和其他基本信息 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1570 | 9066 |
| 10 | EASY | 查一下达州电力集团某个台区下面的计量点清单（计量点编号、名称） | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2002 | 7805 |
| 11 | MEDIUM | 按管理单位统计实收电费汇总，要包括收费笔数、实收资金、本月实收和违约金 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3095 | 12651 |
| 12 | MEDIUM | 统计永安电力 2025 年 11-12 月每个账期的户数、电费和电量 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2142 | 8217 |
| 13 | MEDIUM | 查一下某个主户号下关联户 2025 年逐月的电量和电费 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2773 | 7538 |
| 14 | MEDIUM | 按行业类别统计达州电力集团 2023 年 12 月的电量和电费 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2520 | 8002 |
| 15 | MEDIUM | 查永安电力客户的城农网标志和票据类型，列出供电单位、户号、户名 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2532 | 17594 |
| 16 | MEDIUM | 查一下某户号当前的电费欠费、欠违约金、钱包余额和总欠费 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2975 | 10250 |
| 17 | MEDIUM | 对比用户 2025 年 2-7 月的快照算费电价是否发生变化 | OK | 1 | ✅ | ✅ | ❌ | ❌ 未通过 | 7818 | 20974 |
| 18 | MEDIUM | 查合江电力 2025 年 2-7 月抄表电量连续为 0 的用户 | OK | 1 | ❌ | ❌ | ❌ | ❌ 未通过 | 6302 | 25337 |
| 19 | MEDIUM | 按县公司统计 2025 年 7 月发行的电量和电费 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2383 | 7373 |
| 20 | MEDIUM | 查一段时间的收费金额、预收金额，以及它们抵扣的电费账期 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2691 | 9565 |
| 21 | MEDIUM | 查用户的变压器信息和启用停用时间（含单位编码、用户编号、变压器容量） | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2302 | 17366 |
| 22 | MEDIUM | 查一下计量点级别为空的用户和计量点（供电所、户号、计量点编号） | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 1713 | 8538 |
| 23 | HARD | 达州电力集团近一年（2025-11 至 2026-10）的欠费客户清单：要户号、户名、用电类别、欠费金额和近两年违约次数 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3023 | 18070 |
| 24 | HARD | 查一下各关口计量点的信息：计量点编号、名称、所属线路台区、电能表出厂编号、倍率和最后抄表日期 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 2629 | 9165 |
| 25 | HARD | 查永安电力某时间段的收费明细：户号、户名、台区、抄表段、收费员、收费金额、实收电费和违约金 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3952 | 11253 |
| 26 | HARD | 导出日常档案：单位、抄表段、用户、状态、费控类型、用电分类、电价码、电能表倍率等 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3862 | 17850 |
| 27 | HARD | 查欠费冻结用户明细：户号、户名、应收实收、欠费金额、抄表段、线路、台区、联系方式 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3461 | 11745 |
| 28 | HARD | 按供电所统计用户钱包余额：预收余额减去已收未冲抵的预收金额 | OK | 0 | ❌ | ✅ | ✅ | ❌ 未通过 | 2773 | 14704 |
| 29 | HARD | 查开江电力 2025 年 10 月去除考核表后的线损明细用户电量 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3751 | 15401 |
| 30 | HARD | 查永安电力分布式光伏/发电共用用户的档案信息：发电用户名称、并网日期、发电方式、上网关口计量点 | OK | 0 | ✅ | ✅ | ✅ | ✅ 一次成功 | 3437 | 17591 |

## 4. 未通过明细（供调优定位）

### #17 MEDIUM · 对比用户 2025 年 2-7 月的快照算费电价是否发生变化

- execStatus：`OK`，修复轮数：1
- 判定：表 ✅ / 字段 ✅ / 片段 ❌

```sql
SELECT t.单位编码, t.单位名称, t.户号, t.户名, t.`2月电价`, t.`3月电价`, t.`4月电价`, t.`5月电价`, t.`6月电价`, t.`7月电价`, CASE WHEN t.base IS NULL THEN '一致' WHEN (t.`2月电价` IS NOT NULL AND t.`2月电价` <> t.base) OR (t.`3月电价` IS NOT NULL AND t.`3月电价` <> t.base) OR (t.`4月电价` IS NOT NULL AND t.`4月电价` <> t.base) OR (t.`5月电价` IS NOT NULL AND t.`5月电价` <> t.base) OR (t.`6月电价` IS NOT NULL AND t.`6月电价` <> t.base) OR (t.`7月电价` IS NOT NULL AND t.`7月电价` <> t.base) THEN '不一致' ELSE '一致' END AS 电价一致性 FROM ( SELECT a.org_no AS 单位编码, o.name AS 单位名称, a.cons_no AS 户号, a.cons_name AS 户名, MAX(CASE WHEN a.ym = 202502 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END) AS `2月电价`, MAX(CASE WHEN a.ym = 202503 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END) AS `3月电价`, MAX(CASE WHEN a.ym = 202504 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END) AS `4月电价`, MAX(CASE WHEN a.ym = 202505 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END) AS `5月电价`, MAX(CASE WHEN a.ym = 202506 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END) AS `6月电价`, MAX(CASE WHEN a.ym = 202507 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END) AS `7月电价`, COALESCE( MAX(CASE WHEN a.ym = 202502 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END), MAX(CASE WHEN a.ym = 202503 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END), MAX(CASE WHEN a.ym = 202504 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END), MAX(CASE WHEN a.ym = 202505 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END), MAX(CASE WHEN a.ym = 202506 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END), MAX(CASE WHEN a.ym = 202507 THEN CONCAT(b.prc_code,'-',c.cat_prc_name) END) ) AS base FROM m_e_cons_snap_arc a JOIN m_e_cons_prc_amt_arc b ON a.id = b.calc_id JOIN ac_org o ON a.org_no = o.id LEFT JOIN m_e_cat_prc c ON b.prc_code = c.prc_code AND b.elec_type_code = c.elec_type_code WHERE a.ym BETWEEN 202502 AND 202507 GROUP BY a.org_no, o.name, a.cons_no, a.cons_name ) AS t
```

### #18 MEDIUM · 查合江电力 2025 年 2-7 月抄表电量连续为 0 的用户

- execStatus：`OK`，修复轮数：1
- 判定：表 ❌ / 字段 ❌ / 片段 ❌

```sql
SELECT DISTINCT o.name AS 供电单位, cons.cons_no AS 用户编号, cons.cons_name AS 用户名称, p2.name AS 用户状态, p1.name AS 用电类别, p3.name AS 供电电压, LEFT(cons.build_date,10) AS 立户日期 FROM m_c_cons cons JOIN ac_org o ON cons.org_no = o.id AND o.id LIKE '5100108%' JOIN (SELECT e1.cons_id FROM m_e_cons_snap_arc e1 WHERE e1.ym BETWEEN 202502 AND 202507 AND e1.org_no LIKE '5100108%' GROUP BY e1.cons_id HAVING COUNT(DISTINCT e1.ym) = 6 AND SUM(CASE WHEN e1.calc_mark = '0' THEN 1 ELSE 0 END) = 6) dl ON cons.id = dl.cons_id LEFT JOIN m_p_code p1 ON p1.code_type = 'elecTypeCode' AND p1.value = cons.elec_type_code LEFT JOIN m_p_code p2 ON p2.code_type = 'statusCode' AND p2.value = cons.status_code LEFT JOIN m_p_code p3 ON p3.code_type = 'psVoltCode' AND p3.value = cons.volt_code WHERE cons.status_code <> '9' ORDER BY 1, 2
```

### #28 HARD · 按供电所统计用户钱包余额：预收余额减去已收未冲抵的预收金额

- execStatus：`OK`，修复轮数：0
- 判定：表 ❌ / 字段 ✅ / 片段 ✅

```sql
SELECT ac.name AS 供电所, COUNT(DISTINCT mcc.cons_no) AS 用户数, SUM(IFNULL(bal.prepay_bal,0) - IFNULL(pf.prepay_amt,0)) AS 可用钱包余额合计 FROM m_c_cons mcc JOIN ac_org ac ON mcc.org_no = ac.id LEFT JOIN m_a_acct_bal bal ON bal.cons_no = mcc.cons_no LEFT JOIN (SELECT cons_no, SUM(prepay_amt) AS prepay_amt FROM m_a_prepay_flow WHERE prepay_date > '20260201' GROUP BY cons_no) pf ON pf.cons_no = mcc.cons_no WHERE mcc.org_no LIKE '5100102%' GROUP BY ac.name ORDER BY 可用钱包余额合计 DESC
```

## 5. 结论与调优建议


> 注意：本报告是**自动口径**（SQL 能跑 + 表/字段/片段命中），不等于业务口径正确率；业务口径需人工逐条核对。
