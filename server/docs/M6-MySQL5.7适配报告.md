# M6 · MySQL 5.7 适配报告（P0）

- 日期：2026-11-12
- 背景：生产只读库实测为 **MySQL 5.7.27（Percona XtraDB Cluster）**，不支持 CTE（`WITH`）与窗口函数（`OVER()`）。
  开发期示例库是 MySQL 8.0.27，导致此前生成的 SQL 可能带 CTE，到生产库必然报 1064。
- 本轮目标：提示词切到 5.7、禁用 CTE/窗口函数、加代码级拦截、回归评测与 5 个诱发问题验证。

---

## 1. 变更清单

| # | 位置 | 变更 |
|---|---|---|
| 1 | GENERATE 提示词第一行 | `MySQL 8.0` → **`MySQL 5.7`** |
| 2 | GENERATE 规则 2 | `只输出单条 SELECT 查询（可用 WITH）` → **`只输出单条 SELECT 查询（禁止 WITH/CTE）`** |
| 3 | GENERATE 新增规则 12 | 禁止 CTE（WITH）与窗口函数（OVER()），改用嵌套子查询/派生表 |
| 4 | GENERATE 新增规则 13 | 禁止 MySQL 8 才有的 JSON_TABLE、LATERAL、递归 CTE 等 |
| 5 | 注入的 schema 文本头 | `## 数据库：MySQL 8.0` → **`## 数据库：MySQL 5.7`**（`schema_context.py`） |
| 6 | `sql_guard.py`（代码级兜底） | ① 只允许 SELECT 开头（WITH 直接拒）；② AST 检测到 `exp.CTE` 或 `exp.Window` 直接判失败，错误信息提示改用子查询/派生表 |
| 7 | REPAIR 提示词 | 加一句"目标库 MySQL 5.7：禁止 WITH/CTE 与 OVER() 窗口函数，用子查询/派生表替代" |

- 旧提示词备份：`server/docs/.prompt-backup-m6.json`
- **完整 GENERATE 提示词全文**：`server/docs/M6-GENERATE提示词全文.md`（供 Lead 同步 `docs/03 §4.1`）

### 1.1 规则 diff（GENERATE）

```diff
-你是电力营销系统的资深数据分析师，...可在 MySQL 8.0 上直接执行的查询语句。
+你是电力营销系统的资深数据分析师，...可在 MySQL 5.7 上直接执行的查询语句。
-2. 只输出单条 SELECT 查询（可用 WITH），禁止 INSERT/UPDATE/DELETE/DDL。
+2. 只输出单条 SELECT 查询（禁止 WITH/CTE），禁止 INSERT/UPDATE/DELETE/DDL。
 ...
 11. 代码型枚举字段...
+12. 目标数据库是 MySQL 5.7，禁止使用 CTE（WITH 语法）和窗口函数（OVER()），它们不被支持。需要复杂子查询时用嵌套子查询或临时派生表（FROM (SELECT ...) t）替代。
+13. 日期格式函数注意：DATE_FORMAT 可用；不要使用 MySQL 8 才有的 JSON_TABLE、LATERAL、递归 CTE 等特性。
```

---

## 2. 30 条评测回归（v3 → v4）

| 指标 | v3（8.0 提示词） | v4（5.7 提示词） | 变化 |
|---|---|---|---|
| 一次成功率 | 100.0%（30/30） | **96.7%（29/30）** | -3.3 个百分点 |
| 修复后成功率 | 100.0% | **100.0%（30/30）** | 0 |
| 可执行率 | 100.0% | 100.0% | 0 |
| 表/字段/片段命中率 | 100% | 100% | 0 |
| 平均耗时 | 1656 ms | 1950 ms | +294 ms |
| 平均 tokens | 2415 | 2449 | +34 |
| 成本/30 条 | 0.184370 元 | 0.187614 元 | +0.0032 元 |

**唯一"一次不成功"的是 #19（安装了电能表的计量点清单）**，原因**不是提示词回退**，而是评测期间知识库被外部异步修改：

- 评测时 `c_bdzz` 只剩 `bz` 一个字段是已审核（其余 5 个待审），模型按可用 schema 写了 `c_bdzz.bdzzh`（未审核字段）→ sql_guard 正确拦截 → REPAIR 一轮后成功。
- 日志：`SQL 校验失败，触发修复：['字段 c_bdzz.bdzzh 不存在（c_bdzz 的可用字段：bz）']`。
- 结论：**修复后成功率仍 100%**；等演示态知识库恢复（51/6）后重跑，预计可回到 30/30 一次成功。
- 说明：v3/v4 之间除提示词外，库状态也有外部改动（52/5 vs 51/6），这一点如实记录。

**5.7 语法扫描**：对 v4 全部 30 条 SQL 做 `WITH`/`OVER(` 正则扫描 + sqlglot(MySQL) AST 检查 → **含 CTE/窗口函数/解析失败的题数：0**。

---

## 3. 5 个"天然诱发 CTE"的问题（真实调用）

| # | 类型 | execStatus | 修复轮数 | 行数 | 含 WITH | 含 OVER() | sqlglot 解析 | 5.7 语法判定 |
|---|---|---|---|---|---|---|---|---|
| 1 | 环比 | OK | 0 | 88 | 否 | 否 | 通过 | ✅ |
| 2 | 同比 | OK | 0 | 5 | 否 | 否 | 通过 | ✅ |
| 3 | 排名 Top N | OK | 0 | 10 | 否 | 否 | 通过 | ✅ |
| 4 | 去重计数 | OK | 0 | 5 | 否 | 否 | 通过 | ✅ |
| 5 | 分组内比较 | OK | **1** | 11 | 否 | 否 | 通过 | ✅ |

**汇总：5/5 全部不含 WITH / OVER()，全部可执行，合计 1 轮修复。**

### 3.1 环比（v3 时代就是 CTE 的题）

```sql
SELECT y.yhbh AS 用户编号, y.yhmc AS 用户名称,
       ROUND(d9.ydl, 2) AS 上月用电量, ROUND(d10.ydl, 2) AS 本月用电量,
       ROUND((d10.ydl - d9.ydl) / d9.ydl * 100, 2) AS 环比变化率
FROM c_ydl d10
JOIN c_ydl d9 ON d10.yhbh = d9.yhbh AND d9.ym = '202609'
JOIN c_yhxx y ON d10.yhbh = y.yhbh
WHERE d10.ym = '202610' AND d9.ydl > 0
  AND (d10.ydl - d9.ydl) / d9.ydl * 100 < -20
ORDER BY 环比变化率 ASC
```

→ 用**自连接**替代 CTE，5.7 完全支持。

### 3.2 同比

```sql
SELECT CASE a.gds WHEN 'YC' THEN '城东供电所' WHEN 'CN' THEN '城南供电所'
       WHEN 'XC' THEN '新城供电所' WHEN 'BH' THEN '滨海供电所'
       WHEN 'LA' THEN '临安供电所' ELSE a.gds END AS 供电所,
       SUM(CASE WHEN b.ym = '202610' THEN b.ysje ELSE 0 END) AS 本期应收电费,
       SUM(CASE WHEN b.ym = '202510' THEN b.ysje ELSE 0 END) AS 同期应收电费,
       ROUND((SUM(CASE WHEN b.ym = '202610' THEN b.ysje ELSE 0 END)
              - SUM(CASE WHEN b.ym = '202510' THEN b.ysje ELSE 0 END))
             / SUM(CASE WHEN b.ym = '202510' THEN b.ysje ELSE 0 END) * 100, 2) AS 同比变化率
FROM c_khxx a JOIN c_ysdf b ON a.khbh = b.khbh
WHERE b.ym IN ('202610', '202510')
GROUP BY a.gds
ORDER BY 同比变化率 DESC
```

→ 用**条件聚合**替代"两个子查询互连"，5.7 支持。（示例库没有 2025 年数据，只验证语法/可执行，不验证数值。）

### 3.3 排名 Top N

```sql
SELECT d.yhbh AS 用户编号, y.yhmc AS 用户名称, d.ydl AS 用电量
FROM c_ydl d LEFT JOIN c_yhxx y ON d.yhbh = y.yhbh
WHERE d.ym = '202610'
ORDER BY d.ydl DESC
LIMIT 10
```

→ 全局 Top N 用 `ORDER BY + LIMIT`，不需要窗口函数；规则 3（用户明确要前 N 才写 LIMIT）正确生效。

### 3.4 去重计数

```sql
SELECT CASE a.gds WHEN 'YC' THEN '城东供电所' WHEN 'CN' THEN '城南供电所'
       WHEN 'XC' THEN '新城供电所' WHEN 'BH' THEN '滨海供电所'
       WHEN 'LA' THEN '临安供电所' ELSE a.gds END AS 供电所,
       COUNT(DISTINCT a.khbh) AS 客户数
FROM c_khxx a
GROUP BY a.gds
ORDER BY 客户数 DESC
```

→ `COUNT(DISTINCT)` + `GROUP BY`，5.7 支持。

### 3.5 分组内比较（本轮唯一修复题）

第一次尝试报错 `Unknown column 't.tqmc'`，自动修复后最终 SQL：

```sql
SELECT t.gds AS 供电所代码,
       CASE t.gds WHEN 'YC' THEN '城东供电所' WHEN 'CN' THEN '城南供电所'
                  WHEN 'XC' THEN '新城供电所' WHEN 'BH' THEN '滨海供电所'
                  WHEN 'LA' THEN '临安供电所' ELSE t.gds END AS 供电所,
       y.yhbh AS 用户编号, y.yhmc AS 用户名称, tq.tqmc AS 台区名称,
       f.qfje AS 欠费金额, t.avg_qfje AS 本所平均欠费金额
FROM (
    SELECT k.gds, AVG(s.qfje) AS avg_qfje
    FROM c_khxx k JOIN c_ysdf s ON k.khbh = s.khbh
    WHERE s.ym = '202610' AND s.qfje > 0
    GROUP BY k.gds
) t
JOIN c_khxx k2 ON k2.gds = t.gds
JOIN c_yhxx y ON y.khbh = k2.khbh
JOIN c_tq tq ON y.tqbh = tq.tqbh
JOIN c_ysdf f ON f.yhbh = y.yhbh AND f.ym = '202610'
WHERE f.qfje > 0 AND f.qfje > t.avg_qfje
ORDER BY t.gds, f.qfje DESC
```

→ 用**派生表 + 关联**替代 `AVG(...) OVER (PARTITION BY ...)`，5.7 支持；修复 1 轮来自列名写错（`t.tqmc`），与 CTE 无关。

---

## 4. 5.7 下的能力边界（如实记录）

1. **全局 Top N**：`ORDER BY ... LIMIT N` 完全够用。
2. **环比/同比**：自连接或条件聚合可替代 CTE，5 题验证通过。
3. **去重计数**：`COUNT(DISTINCT ...)` 够用。
4. **分组内比较（与本组平均/最值比较）**：派生表 + 关联可做，但**SQL 会变长、模型出错概率上升**（本轮第 5 题就需要 1 轮修复）。
5. **"每组内排名前 N"（如每个供电所前 3 名）**：5.7 无窗口函数，只能用相关子查询实现，复杂且性能差；**本轮没有强验证**，属于准确率风险点，建议这类需求人工兜底。
6. **递归查询 / JSON_TABLE / LATERAL**：5.7 完全不支持，已在规则 13 明令禁止。
7. **严格模式差异**：示例库 8.0 的 `sql_mode` 可能与生产 5.7 不同（`ONLY_FULL_GROUP_BY` 等），本轮未在真实 5.7 上执行，只做了语法层校验。

---

## 5. 验证方法说明（未覆盖的部分）

- ✅ 提示词/规则改动：dry-run diff + 备份 + apply + 回读校验
- ✅ 30 条评测真实跑：修复后 100%，5.7 语法扫描 0 违规
- ✅ 5 个 CTE 诱发问题真实跑：0 个含 WITH/OVER，sqlglot(MySQL) 解析通过
- ⚠️ **没有在真实 5.7 库上执行**（生产只读账号未接入本系统；示例库仍是 8.0.27）。5.7 的语法子集比 8.0 小，我们已禁用相关特性；但函数级差异（日期函数边界、GROUP BY 严格模式、保留字）无法靠 sqlglot 完全验证。
- 下一步建议：数据迁移/表池就绪后，把 `DB_RO_URL` 切到真实 5.7 只读库跑一轮 smoke（3~5 条真实问题），再跑 30 条评测做最终基线。

---

## 6. 结论

| 问题 | 结论 |
|---|---|
| 规则是否改了？ | 是：版本改 5.7、规则 2 去掉 WITH、新增规则 12/13；REPAIR 也加了约束；guard 代码级拦截。 |
| 评测是否下降？ | **修复后成功率持平 100%**；一次成功率 96.7%（唯一一条是外部改动知识库导致，非提示词回退，详见 §2）。 |
| 5 个诱发题是否有 CTE/窗口函数？ | **都没有**；5/5 可执行；1 条经 1 轮修复（列名错误）。 |
| 5.7 下是否有做不到的表达？ | 有："每组内排名前 N"类需相关子查询，复杂且易错，建议人工兜底；已列入风险。 |
| 是否建议上线规则？ | 建议上线；这是硬性兼容要求，不换回 8.0 写法。 |
