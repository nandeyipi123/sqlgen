# 07 · 评测报告（自动生成）

- 生成时间：2026-12-15 10:40:38
- 评测集：`eval-questions-epmp-blind.jsonl`，共 **28** 条
- 试跑档位：`沿用库当前档位（--keep-mode，ds_id=2）：SCHEMA`
- 大模型：请求 `deepseek-chat`，实际返回 `deepseek-flash`、`deepseek-chat`、`deepseek-v4.1-flash`

**自动判定口径**（人工口径正确率需另看）：

- 可执行 = `execStatus in (OK, SCHEMA_OK)`（SCHEMA 档位 EXPLAIN 通过 → `SCHEMA_OK` 也算可执行）
- 表命中 = SQL 实际用到的表包含 `expectTables` 全部表
- 字段命中 = SQL 文本包含 `expectFields` 全部字段
- 片段命中 = SQL 文本包含 `mustContain` 全部片段
- 输出列完整 = 最外层 SELECT 输出列/别名包含 `expectColumns` 全部（未配置该字段的题目跳过）
- 组织编号命中 = SQL 文本包含 `expectOrgNos` 全部编号（未配置则跳过）
- 反模式零触发 = SQL 不命中 `forbidPatterns` 任一正则（未配置则跳过）
- 关联表命中 = SQL 实际用到的表包含 `expectJoinTables` 全部（未配置则跳过）
- **一次成功** = 以上全满足且 `repairRounds == 0`
- **修复后成功** = 以上全满足（允许经过自动修复）
- `NULL AS` 占位只统计题数、不判错（缺列时鼓励诚实输出 `NULL AS`，不胡编字段）

## 1. 总览

| 指标 | 数值 |
|---|---|
| 一次成功率 | 67.9%（19/28） |
| 修复后成功率 | 67.9%（19/28） |
| 可执行率 | 96.4% |
| 表命中率 | 92.9% |
| 字段命中率 | 78.6% |
| 片段命中率 | 71.4% |
| 输出列完整率（column_coverage_rate） | 96.4%（27/28 题），平均列覆盖 96.4% |
| 组织编号过滤命中率（org_filter_rate） | 96.4%（27/28 题） |
| 反模式零触发率（no_antipattern_rate） | 100.0%（12/12 题） |
| 关联表命中率（expectJoinTables） | 84.2%（16/19 题） |
| NULL AS 占位题数（null_placeholder_count） | 3 题 |
| 平均耗时 | 7728 ms |
| 平均 Prompt Tokens | 11728 |
| 平均 tokens（输入+输出） | 12821 |
| tokens 合计 | 输入 328403 / 输出 30588 |
| 成本合计（估算） | 0.901510 元 |

- 含 `NULL AS` 占位的题目：#16、#17、#18（仅统计，不判错；缺列时是诚实占位）

> 新指标口径：`*_rate` 为百分数（0~100）；分母是**配置了对应字段的题目数**（未配置的维度显示 `-`）；`column_avg_coverage` 为有 `expectColumns` 题目的平均列覆盖率。

## 2. 分层结果

| 难度 | 条数 | 一次成功率 | 修复后成功率 | 可执行率 | 表命中率 | 字段命中率 | 片段命中率 | 输出列完整率 | 组织过滤 | 反模式零触发 | 关联表 | NULL AS | 平均耗时 | 平均 tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EASY | 5 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 2 | 6628 ms | 13165 |
| MEDIUM | 12 | 66.7% | 66.7% | 100.0% | 91.7% | 75.0% | 66.7% | 100.0% | 100.0% | 100.0% | 87.5% | 1 | 6536 ms | 12320 |
| HARD | 11 | 54.5% | 54.5% | 90.9% | 90.9% | 72.7% | 63.6% | 90.9% | 90.9% | 100.0% | 77.8% | 0 | 9527 ms | 13210 |

## 3. 逐条明细

| # | 难度 | 分类 | 问题 | execStatus | 修复轮数 | 表 | 字段 | 片段 | 输出列 | org | 反模式 | 关联表 | 自动判定 | 耗时(ms) | tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | HARD | 跨案例 | 请查询组织编号为 5100150 的客户档案、执行电价与近一年欠费金额（2025-11 至 2026-10），包括列：户号、户名、用电类别、执行电价名称、欠费金额 | - | 0 | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ 未通过 | 22553 | 26089 |
| 2 | HARD | 跨案例 | 请查询组织编号为 5100120 的客户档案、计量点与电能表信息（含最后抄表日期），包括列：户号、户名、计量点编号、计量点名称、电能表出厂编号、最后抄表日期 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ 未通过 | 6891 | 10343 |
| 3 | HARD | 跨案例 | 请查询组织编号为 5100102 的缴费记录、钱包余额与抄表段台区归属（2026 年 1-10 月），包括列：户号、户名、缴费月份、收费金额、预收余额、抄表段名称、台区名称 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ 一次成功 | 7361 | 9901 |
| 4 | MEDIUM | 跨案例 | 请查询组织编号为 5100150 的客户档案、变压器与计量点信息，包括列：户号、户名、变压器名称、铭牌容量、计量点编号、台区名称 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | — | ✅ | ✅ 一次成功 | 6072 | 15505 |
| 5 | HARD | 跨案例 | 请查询组织编号为 5100434 的客户档案、证件与联系方式，包括列：户号、户名、证件类型、证件号码、联系方式 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | — | ✅ | ✅ 一次成功 | 5528 | 9478 |
| 6 | MEDIUM | 跨案例 | 请查询组织编号为 5100105 的客户档案、计量点与线路台区信息，包括列：户号、户名、抄表段名称、台区名称、线路名称 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ 一次成功 | 5569 | 12001 |
| 7 | HARD | 跨案例 | 请查询组织编号为 5100120 的客户档案、欠费金额与联系方式，包括列：户号、户名、欠费金额、联系方式 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | — | ✅ | ✅ 一次成功 | 6064 | 14513 |
| 8 | HARD | 跨案例 | 请查询组织编号为 5100150 的发电客户、公共连接点与发电项目信息，包括列：发电用户编号、发电用户名称、首次并网日期、项目名称、线路名称、台区名称 | SCHEMA_OK | 0 | ✅ | ❌ | ❌ | ✅ | ✅ | — | ✅ | ❌ 未通过 | 7486 | 12113 |
| 9 | MEDIUM | 跨案例 | 请查询组织编号为 5100108 的客户 2026 年 10 月执行电价与结算电量电费，包括列：户号、户名、电价名称、结算电量、结算电费 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | — | ✅ | ✅ 一次成功 | 5084 | 12255 |
| 10 | MEDIUM | 跨案例 | 请查询组织编号为 5100102 的客户档案、变压器与台区信息，包括列：户号、户名、变压器名称、变压器容量、投运日期、台区名称 | SCHEMA_OK | 0 | ✅ | ❌ | ❌ | ✅ | ✅ | — | — | ❌ 未通过 | 6084 | 14406 |
| 11 | MEDIUM | 跨案例 | 请查询组织编号为 5100120 的客户受电点、计量点与执行电价，包括列：户号、户名、受电点名称、计量点编号、执行电价名称 | SCHEMA_OK | 0 | ✅ | ❌ | ❌ | ✅ | ✅ | — | ✅ | ❌ 未通过 | 7369 | 13714 |
| 12 | HARD | 跨案例 | 请查询组织编号为 5100434 的客户缴费记录与缴费终端信息（2026 年 1-10 月），包括列：户号、户名、收费日期、收费金额、收费员、缴费终端类型、缴费终端编号 | SCHEMA_OK | 0 | ✅ | ❌ | ❌ | ✅ | ✅ | — | — | ❌ 未通过 | 9678 | 10766 |
| 13 | MEDIUM | 缺失列 | 请查询组织编号为 5100150 的客户档案工商信息，包括列：户号、户名、法定代表人、注册资本、企业规模、年生产总值 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | — | — | ✅ 一次成功 | 5661 | 9239 |
| 14 | EASY | 缺失列 | 请查询组织编号为 5100120 的客户受电点补充信息，包括列：户号、户名、受电点名称、自备电源容量、受电点备注 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | — | ✅ | ✅ 一次成功 | 4757 | 9685 |
| 15 | EASY | 缺失列 | 请查询组织编号为 5100102 的客户电能表资产信息，包括列：户号、户名、电能表资产编号、出厂编号、制造单位、综合倍率、安装日期 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | — | — | ✅ 一次成功 | 8713 | 12373 |
| 16 | MEDIUM | 缺失列 | 请查询组织编号为 5100105 的客户证件信息，包括列：户号、户名、证件名称、证件号码、证件生效日期、证件到期日期 | SCHEMA_OK | 0 | ✅ | ❌ | ❌ | ✅ | ✅ | — | ✅ | ❌ 未通过 | 7848 | 7873 |
| 17 | EASY | 缺失列 | 请查询组织编号为 5100118 的客户基础信息与客户画像标签，包括列：户号、户名、用电地址、客户星座、信用评分 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | — | — | ✅ 一次成功 | 6474 | 13951 |
| 18 | EASY | 缺失列 | 请查询组织编号为 5100434 的客户基础信息与客户特征标签，包括列：户号、户名、用电地址、客户血型、客户星座 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | — | — | ✅ 一次成功 | 5940 | 13853 |
| 19 | HARD | 口径陷阱 | 请查询组织编号为 5100150 的客户历史欠费明细（2025 年 11 月至 2026 年 10 月），包括列：户号、户名、应收年月、应收电费、实收电费、欠费金额 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | — | ✅ | ✅ 一次成功 | 8622 | 16460 |
| 20 | MEDIUM | 口径陷阱 | 请查询组织编号为 5100120 的正常用电客户清单（剔除已销户），包括列：户号、户名、用电类别、供电电压等级、建档日期 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | — | ✅ 一次成功 | 6084 | 9412 |
| 21 | HARD | 口径陷阱 | 请查询组织编号为 5100118 的客户 2025 年 2-7 月执行电价明细（含电价版本），包括列：户号、户名、电价编码、电价名称、电价版本、结算电量、结算电费 | SCHEMA_OK | 1 | ✅ | ✅ | ❌ | ✅ | ✅ | — | ✅ | ❌ 未通过 | 18886 | 18069 |
| 22 | HARD | 口径陷阱 | 请查询组织编号为 5100150 的客户联系方式清单（每户一行，多个手机号合并展示），包括列：户号、户名、联系方式 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ 一次成功 | 4530 | 6754 |
| 23 | MEDIUM | 口径陷阱 | 请查询组织编号为 5100120 或 5100108 的客户清单（两个组织合并查询），包括列：供电所、户号、户名、用电类别、建档日期 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | — | ✅ 一次成功 | 6061 | 12101 |
| 24 | HARD | 口径陷阱 | 请查询组织编号为 5100102 的各供电所截至 2026 年 2 月 1 日的预收余额与已收未冲抵金额，包括列：供电所、户号、户名、预收余额、已收未冲抵金额、可用余额 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | — | ✅ 一次成功 | 7205 | 10833 |
| 25 | MEDIUM | 枚举翻译 | 请查询组织编号为 5100150 的客户清单（枚举字段翻译为中文），包括列：户号、户名、用电类别、行业类别、供电电压等级、费控类型 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ 一次成功 | 6818 | 16127 |
| 26 | MEDIUM | 枚举翻译 | 请查询组织编号为 5100120 的计量点清单（枚举字段翻译为中文），包括列：户号、户名、计量点编号、计量点名称、计量点分类、计量点状态、计量点用途 | SCHEMA_OK | 0 | ❌ | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ | ❌ 未通过 | 9549 | 13536 |
| 27 | MEDIUM | 枚举翻译 | 请查询组织编号为 5100102 的发电客户清单（枚举字段翻译为中文），包括列：发电用户编号、发电用户名称、发电客户状态、发电方式、消纳方式、并网电压等级 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ 一次成功 | 6237 | 11677 |
| 28 | EASY | 枚举翻译 | 请查询组织编号为 5100108 的客户清单（行业与用户分类枚举翻译为中文），包括列：户号、户名、行业类别、用户分类、用电类别 | SCHEMA_OK | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ 一次成功 | 7260 | 15964 |

## 4. 未通过明细（供调优定位）

### #1 HARD · 跨案例 · 请查询组织编号为 5100150 的客户档案、执行电价与近一年欠费金额（2025-11 至 2026-10），包括列：户号、户名、用电类别、执行电价名称、欠费金额

- execStatus：`None`，修复轮数：0
- 报错：`生成的 SQL 未通过校验：字段 m_a_rcvbl_flow_arc.org_no 不存在（m_a_rcvbl_flow_arc 的可用字段：acct_name、agreement_id、amt_type、bank_acct、bank_code、calc_id、card_type、check_date、check_emp_no、check_status、cons_no、cons_sort_code），请换个说法或补充条件`
- 判定：可执行 ❌ / 表 ❌ / 字段 ❌ / 片段 ❌
- 缺少期望表：`m_c_cons`、`m_c_cons_prc`、`m_e_cat_prc`、`m_a_rcvbl_flow`、`m_a_rcvbl_flow_arc`
- 缺少期望字段：`m_c_cons.cons_no`、`m_c_cons.cons_name`、`m_c_cons.elec_type_code`、`m_c_cons_prc.prc_code`、`m_e_cat_prc.cat_prc_name`、`m_a_rcvbl_flow.rcvbl_amt`、`m_a_rcvbl_flow_arc.rcvbl_amt`
- 新维度：输出列 ❌ / 组织编号 ❌ / 反模式 ✅ / 关联表 ❌
- 输出列缺失：`户号`、`户名`、`用电类别`、`执行电价名称`、`欠费金额`（实际输出：未解析到输出列）
- 组织编号缺失：`5100150`
- 缺少关联表：`m_a_rcvbl_flow_arc`

```sql
-- 无 SQL
```

### #2 HARD · 跨案例 · 请查询组织编号为 5100120 的客户档案、计量点与电能表信息（含最后抄表日期），包括列：户号、户名、计量点编号、计量点名称、电能表出厂编号、最后抄表日期

- execStatus：`SCHEMA_OK`，修复轮数：0
- 判定：可执行 ✅ / 表 ✅ / 字段 ✅ / 片段 ✅
- 新维度：输出列 ✅ / 组织编号 ✅ / 反模式 ✅ / 关联表 ❌
- 缺少关联表：`m_c_meter_mp_rela`

```sql
SELECT a.cons_no AS 户号, a.cons_name AS 户名, b.mp_no AS 计量点编号, b.mp_name AS 计量点名称, c.made_no AS 电能表出厂编号, DATE_FORMAT(d.last_mr_date,'%Y-%m-%d') AS 最后抄表日期 FROM m_c_cons a JOIN m_c_mp b ON b.cons_id = a.id LEFT JOIN m_c_meter c ON c.mp_id = b.id AND c.cons_id = a.id LEFT JOIN (SELECT r.meter_id, MAX(r.mr_date) AS last_mr_date FROM m_c_meter_read r GROUP BY r.meter_id) d ON d.meter_id = c.id WHERE a.org_no LIKE '5100120%' ORDER BY a.cons_no, b.mp_no, c.made_no
```

### #8 HARD · 跨案例 · 请查询组织编号为 5100150 的发电客户、公共连接点与发电项目信息，包括列：发电用户编号、发电用户名称、首次并网日期、项目名称、线路名称、台区名称

- execStatus：`SCHEMA_OK`，修复轮数：0
- 判定：可执行 ✅ / 表 ✅ / 字段 ❌ / 片段 ❌
- 缺少期望字段：`m_c_fc_proinfo.prj_name`
- 新维度：输出列 ✅ / 组织编号 ✅ / 反模式 ✅ / 关联表 ✅

```sql
SELECT a.gc_no AS 发电用户编号, a.gc_name AS 发电用户名称, CONCAT(DATE_FORMAT(a.gc_date,'%Y-%m-%d'),'') AS 首次并网日期, y.pro_no AS 项目名称, ln.line_name AS 线路名称, tg.tg_name AS 台区名称 FROM m_c_fc_gc a LEFT JOIN m_c_fc_proinfo_gc_rela x ON x.gc_id = a.id LEFT JOIN m_c_fc_proinfo y ON x.proinfo_id = y.id LEFT JOIN m_c_fc_gn b ON a.id = b.gc_id LEFT JOIN m_g_line ln ON b.line_id = ln.id LEFT JOIN m_g_tg tg ON b.tg_id = tg.id WHERE a.org_no LIKE '5100150%' AND a.fc_cust_type = '2' ORDER BY a.gc_no, y.pro_no
```

### #10 MEDIUM · 跨案例 · 请查询组织编号为 5100102 的客户档案、变压器与台区信息，包括列：户号、户名、变压器名称、变压器容量、投运日期、台区名称

- execStatus：`SCHEMA_OK`，修复轮数：0
- 判定：可执行 ✅ / 表 ✅ / 字段 ❌ / 片段 ❌
- 缺少期望字段：`m_g_tran.frst_run_date`
- 新维度：输出列 ✅ / 组织编号 ✅ / 反模式 ✅ / 关联表 ✅

```sql
SELECT c.cons_no AS 户号, c.cons_name AS 户名, t.tran_name AS 变压器名称, t.plate_cap AS 变压器容量, DATE_FORMAT(t.actual_start_date,'%Y-%m-%d') AS 投运日期, tg.tg_name AS 台区名称 FROM m_c_cons c LEFT JOIN m_g_tran t ON t.cons_id = c.id LEFT JOIN m_c_mp mp ON mp.cons_id = c.id AND mp.type_code = '01' LEFT JOIN m_g_tg tg ON tg.id = mp.tg_id WHERE c.org_no LIKE '5100102%' ORDER BY c.cons_no
```

### #11 MEDIUM · 跨案例 · 请查询组织编号为 5100120 的客户受电点、计量点与执行电价，包括列：户号、户名、受电点名称、计量点编号、执行电价名称

- execStatus：`SCHEMA_OK`，修复轮数：0
- 判定：可执行 ✅ / 表 ✅ / 字段 ❌ / 片段 ❌
- 缺少期望字段：`m_c_sp.sp_name`
- 新维度：输出列 ✅ / 组织编号 ✅ / 反模式 ✅ / 关联表 ✅

```sql
SELECT c.cons_no AS 户号, c.cons_name AS 户名, sp.id AS 受电点名称, mp.mp_no AS 计量点编号, eprc.cat_prc_name AS 执行电价名称 FROM m_c_cons c JOIN m_c_sp sp ON sp.cons_id = c.id JOIN m_c_mp mp ON mp.sp_id = sp.id AND mp.cons_id = c.id AND mp.type_code = '01' AND mp.status_code IN ('01','02') LEFT JOIN m_c_cons_prc cprc ON mp.tariff_id = cprc.id LEFT JOIN m_e_cat_prc eprc ON eprc.prc_code = cprc.prc_code AND eprc.org_no LIKE '5100120%' WHERE c.org_no LIKE '5100120%' ORDER BY c.cons_no, mp.mp_no
```

### #12 HARD · 跨案例 · 请查询组织编号为 5100434 的客户缴费记录与缴费终端信息（2026 年 1-10 月），包括列：户号、户名、收费日期、收费金额、收费员、缴费终端类型、缴费终端编号

- execStatus：`SCHEMA_OK`，修复轮数：0
- 判定：可执行 ✅ / 表 ✅ / 字段 ❌ / 片段 ❌
- 缺少期望字段：`m_a_pc_tran.terminal_type`、`m_a_pc_tran.terminal_no`
- 新维度：输出列 ✅ / 组织编号 ✅ / 反模式 ✅ / 关联表 ✅

```sql
SELECT pf.cons_no AS 户号, g.cons_name AS 户名, DATE_FORMAT(pf.charge_date,'%Y-%m-%d') AS 收费日期, pf.rcv_amt AS 收费金额, us.user_name AS 收费员, p.name AS 缴费终端类型, t.bank_serial AS 缴费终端编号 FROM m_a_pay_flow pf LEFT JOIN m_c_cons g ON pf.cons_no = g.cons_no LEFT JOIN ac_user us ON pf.charge_emp_no = us.id LEFT JOIN m_p_code p ON p.code_type = 'payMode' AND p.`value` = pf.pay_mode LEFT JOIN (SELECT charge_id, MIN(bank_serial) AS bank_serial FROM m_a_pc_tran GROUP BY charge_id) t ON t.charge_id = pf.id WHERE pf.org_no LIKE '5100434%' AND pf.charge_date >= '2026-01-01 00:00:00' AND pf.charge_date <= '2026-10-31 23:59:59'
```

### #16 MEDIUM · 缺失列 · 请查询组织编号为 5100105 的客户证件信息，包括列：户号、户名、证件名称、证件号码、证件生效日期、证件到期日期

- execStatus：`SCHEMA_OK`，修复轮数：0
- 判定：可执行 ✅ / 表 ✅ / 字段 ❌ / 片段 ❌
- 缺少期望字段：`m_c_cert.cert_name`、`m_c_cert.cert_effect_date`、`m_c_cert.cert_expire_date`
- 新维度：输出列 ✅ / 组织编号 ✅ / 反模式 ✅ / 关联表 ✅
- 含 `NULL AS` 占位（不判错，仅记录；缺列时允许诚实占位）

```sql
SELECT a.cons_no AS 户号, a.cons_name AS 户名, p.name AS 证件名称, c.cert_no AS 证件号码, NULL AS 证件生效日期, NULL AS 证件到期日期 FROM m_c_cons a LEFT JOIN m_c_cons_cert_rela b ON a.id = b.cons_id LEFT JOIN m_c_cert c ON b.cert_id = c.id LEFT JOIN m_p_code p ON p.code_type = 'certType' AND p.value = c.cert_type_code WHERE a.org_no LIKE '5100105%' ORDER BY a.cons_no
```

### #21 HARD · 口径陷阱 · 请查询组织编号为 5100118 的客户 2025 年 2-7 月执行电价明细（含电价版本），包括列：户号、户名、电价编码、电价名称、电价版本、结算电量、结算电费

- execStatus：`SCHEMA_OK`，修复轮数：1
- 判定：可执行 ✅ / 表 ✅ / 字段 ✅ / 片段 ❌
- 新维度：输出列 ✅ / 组织编号 ✅ / 反模式 ✅ / 关联表 ✅

```sql
SELECT a.cons_no AS 户号, a.cons_name AS 户名, b.prc_code AS 电价编码, c.cat_prc_name AS 电价名称, b.prc_snap_id AS 电价版本, SUM(b.t_settle_pq) AS 结算电量, SUM(b.t_amt) AS 结算电费 FROM m_e_cons_snap_arc a JOIN m_e_cons_prc_amt_arc b ON a.id = b.calc_id LEFT JOIN (SELECT prc_code, MAX(cat_prc_name) AS cat_prc_name FROM m_e_cat_prc GROUP BY prc_code) c ON b.prc_code = c.prc_code WHERE a.org_no LIKE '5100118%' AND a.ym BETWEEN 202502 AND 202507 GROUP BY a.cons_no, a.cons_name, b.prc_code, c.cat_prc_name, b.prc_snap_id
```

### #26 MEDIUM · 枚举翻译 · 请查询组织编号为 5100120 的计量点清单（枚举字段翻译为中文），包括列：户号、户名、计量点编号、计量点名称、计量点分类、计量点状态、计量点用途

- execStatus：`SCHEMA_OK`，修复轮数：0
- 判定：可执行 ✅ / 表 ❌ / 字段 ✅ / 片段 ❌
- 缺少期望表：`m_p_code`
- 新维度：输出列 ✅ / 组织编号 ✅ / 反模式 ✅ / 关联表 ❌
- 缺少关联表：`m_p_code`

```sql
SELECT a.cons_no AS 户号, a.cons_name AS 户名, mp.mp_no AS 计量点编号, mp.mp_name AS 计量点名称, CASE mp.type_code WHEN '01' THEN '用电客户计量点' WHEN '02' THEN '关口' WHEN '03' THEN '台区关口' WHEN '04' THEN '变电站关口' WHEN '05' THEN '电厂关口' ELSE mp.type_code END AS 计量点分类, CASE mp.status_code WHEN '01' THEN '设立' WHEN '02' THEN '在用' WHEN '03' THEN '停用' WHEN '04' THEN '撤销' ELSE mp.status_code END AS 计量点状态, CASE u.usage_type_code WHEN '01' THEN '售电侧结算' WHEN '02' THEN '台区供电考核' WHEN '03' THEN '线路供电考核' WHEN '04' THEN '变电站供电考核' WHEN '05' THEN '趸售供电关口' WHEN '06' THEN '县级供电关口' WHEN '07' THEN '省级供电关口' WHEN '08' THEN '跨省输电关' WHEN '09' THEN '跨区输电关口' WHEN '10' THEN '跨国输电关口' WHEN '11' THEN '发电上网关口' WHEN '1101' THEN '发电关口' WHEN '110101' THEN '机组出口考核' WHEN '1102' THEN '上网关口' WHEN '12' THEN '自发自用考核关口' WHEN '13' THEN '统购统销关口' WHEN '15' THEN '所级供电关口' WHEN '1601' THEN '储能充电' WHEN '1602' THEN '储能放电' ELSE u.usage_type_code END AS 计量点用途 FROM m_c_mp mp LEFT JOIN m_c_cons a ON mp.cons_id = a.id LEFT JOIN (SELECT mp_id, MAX(usage_type_code) AS usage_type_code FROM m_e_mp_para_snap_arc GROUP BY mp_id) u ON u.mp_id = mp.id WHERE mp.org_no LIKE '5100120%' ORDER BY mp.mp_no
```

## 5. 结论与调优建议

- **字段命中率低于表命中率**：优先补知识库（字段中文名 / 枚举 / 口径字典），或把高频正确写法导入范例库。
- **输出列缺列**：`column_coverage_rate` = 96.4%，平均列覆盖 96.4%，看第 4 节「输出列缺失」定位漏了哪些列。
- **组织编号过滤未命中**：`org_filter_rate` = 96.4%，检查组织注入/WHERE 条件是否按 `org_no` 过滤。
- **NULL AS 占位**：3 题含 `NULL AS`（仅统计；缺列时是诚实输出，不应当作编造字段）。

> 注意：本报告是**自动口径**（SQL 能跑 + 表/字段/片段/新维度命中），不等于业务口径正确率；业务口径需人工逐条核对。
