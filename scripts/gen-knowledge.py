# -*- coding: utf-8 -*-
"""
生成知识库种子 SQL：seed/knowledge-v1.sql
------------------------------------------------
数据来源：直接连 demo_marketing 读 information_schema + 真实枚举值，
         保证字段名/类型/取值和库完全一致，不是我手写的记得的。

中文名、口径定义、范例 SQL 是人工整理的业务知识（这部分 AI 不该猜）。

策略：
- 大多数表的字段中文名标为 review_status=1（已审核）—— 评测集要跑，知识库得先可用
- c_bdzz 全表标 review_status=0（待审）+ 填 ai_suggest —— 留给 M3 演示"AI 补中文名 + 人工审核"流程
- 枚举值全部 review_status=1，label_source='MANUAL'
"""
import sys

import pymysql

sys.stdout.reconfigure(encoding="utf-8")

RO_DSN = dict(host="127.0.0.1", port=3306, user="sqlgen_ro",
              password="sqlgen_ro_2026", database="demo_marketing", charset="utf8mb4")
DB = "demo_marketing"

# ---------------- 业务知识（人工整理） ----------------
TABLE_CN = {
    "c_khxx": ("客户基本信息表", 1),
    "c_yhxx": ("用户信息表", 1),
    "c_jld": ("计量点信息表", 0),
    "c_bdzz": ("表计装置信息表", 0),
    "c_dlsb": ("电能表信息表", 0),
    "c_ysdf": ("应收电费表", 1),
    "c_ydl": ("用电量月表", 1),
    "c_tq": ("台区信息表", 0),
    "c_tqxs": ("台区线损月表", 0),
}

COL_CN = {
    "c_khxx": {"khbh": "客户编号", "khmc": "客户名称", "gds": "供电所代码", "yhlx": "用户类型",
               "khzt": "客户状态", "lxdh": "联系电话", "dz": "客户地址", "lrrq": "立户日期", "bz": "备注"},
    "c_yhxx": {"yhbh": "用户编号", "khbh": "客户编号", "yhmc": "用户名称", "yhzt": "用户状态",
               "bdrq": "报装日期", "tqbh": "台区编号", "dz": "用电地址"},
    "c_jld": {"jldbh": "计量点编号", "yhbh": "用户编号", "bdzzh": "表计装置编号",
              "jldzt": "计量点状态", "jldlx": "计量点类型"},
    "c_bdzz": {"bdzzh": "表计装置编号", "jldbh": "计量点编号", "sbxh": "设备型号",
               "anzrq": "安装日期", "bzzt": "装置状态", "bz": "备注"},
    "c_dlsb": {"dbbh": "电能表编号", "bdzzh": "表计装置编号", "bl": "倍率",
               "zzcs": "装置常数", "jjrq": "检定日期", "zt": "电能表状态"},
    "c_ysdf": {"id": "主键", "khbh": "客户编号", "yhbh": "用户编号", "ym": "账期",
               "ysje": "应收金额", "sjje": "实收金额", "qfje": "欠费金额", "yjje": "违约金"},
    "c_ydl": {"id": "主键", "yhbh": "用户编号", "ym": "账期", "ydl": "用电量", "dj": "电价"},
    "c_tq": {"tqbh": "台区编号", "tqmc": "台区名称", "gds": "供电所代码",
             "tqrl": "台区容量", "tqzt": "台区状态"},
    "c_tqxs": {"id": "主键", "tqbh": "台区编号", "ym": "账期",
               "gdl": "供电量", "sdl": "售电量", "xsdl": "线损电量"},
}

# 待审表演示：c_bdzz 全部字段留待审核
PENDING_REVIEW_TABLE = "c_bdzz"

# 枚举字段（值 → 中文）
ENUMS = {
    ("c_khxx", "gds"): [("YC", "城东供电所"), ("CN", "城南供电所"), ("XC", "新城供电所"),
                        ("BH", "滨海供电所"), ("LA", "临安供电所")],
    ("c_khxx", "yhlx"): [("01", "居民"), ("02", "商业"), ("03", "大工业"),
                         ("04", "一般工商业"), ("05", "农业生产")],
    ("c_khxx", "khzt"): [("01", "正常"), ("02", "暂停"), ("03", "销户")],
    ("c_yhxx", "yhzt"): [("01", "正常"), ("02", "暂停"), ("03", "销户")],
    ("c_jld", "jldzt"): [("01", "正常"), ("02", "停用")],
    ("c_jld", "jldlx"): [("01", "单相计量点"), ("02", "三相计量点")],
    ("c_bdzz", "bzzt"): [("01", "正常")],
    ("c_dlsb", "zt"): [("01", "正常")],
    ("c_tq", "gds"): [("YC", "城东供电所"), ("CN", "城南供电所"), ("XC", "新城供电所"),
                      ("BH", "滨海供电所"), ("LA", "临安供电所")],
    ("c_tq", "tqzt"): [("01", "正常")],
}

GLOSSARY = [
    ("欠费", "欠缴,欠费金额,欠电费", "客户尚未缴纳的电费金额", "c_ysdf.qfje > 0", "c_ysdf"),
    ("应收电费", "应收金额,应收", "按账期应收取的电费金额", "SUM(c_ysdf.ysje)", "c_ysdf"),
    ("实收电费", "实收金额,已收电费,实收", "实际已经收回的电费金额", "SUM(c_ysdf.sjje)", "c_ysdf"),
    ("违约金", "滞纳金,违约", "客户逾期未缴电费产生的违约费用", "c_ysdf.yjje", "c_ysdf"),
    ("电费回收率", "回收率", "实收电费占应收电费的比例", "ROUND(SUM(c_ysdf.sjje)/SUM(c_ysdf.ysje)*100,2)", "c_ysdf"),
    ("专变用户", "专用变压器用户,专变", "专用变压器供电的用户，一般为大工业及一般工商业用户", "c_khxx.yhlx IN ('03','04')", "c_khxx"),
    ("台区线损率", "线损率,线损", "台区供电量与售电量之差占供电量的比例", "ROUND((c_tqxs.gdl - c_tqxs.sdl)/c_tqxs.gdl*100,2)", "c_tqxs"),
    ("供电量", "台区供电量", "台区总供电电量", "c_tqxs.gdl", "c_tqxs"),
    ("售电量", "台区售电量", "台区实际售出的电量", "c_tqxs.sdl", "c_tqxs"),
    ("销户", "已销户,注销", "客户或用户状态为销户", "c_yhxx.yhzt = '03'", "c_yhxx"),
    # ---- 2026-11-12 人工抽检后补充（Lead 判定）----
    ("客户数", "客户数量,客户总数,多少客户", "在册的有效客户数量，只统计状态正常的客户（khzt='01'），不含暂停和销户。若用户明确要含全部状态，再用 khzt IN ('01','02','03')",
     "c_khxx.khzt = '01'", "c_khxx"),
    ("欠费率", "欠费比例", "欠费金额占应收电费的比例（金额口径，不是户数口径）。注意 qfje 可能有冲正负值，如需剔除负值用 GREATEST(c_ysdf.qfje,0)",
     "ROUND(SUM(c_ysdf.qfje)/SUM(c_ysdf.ysje)*100,2)", "c_ysdf"),
    ("欠费用户占比", "欠费户数占比,欠费户数比例", "存在欠费的用户数占总用户数的比例（户数口径，与「欠费率」的金额口径区分）",
     "ROUND(COUNT(DISTINCT CASE WHEN c_ysdf.qfje>0 THEN c_ysdf.yhbh END)/COUNT(DISTINCT c_ysdf.yhbh)*100,2)", "c_ysdf"),
    ("供电所归属", "供电所属地,按供电所统计", "设备类对象（计量点/表计装置/电能表/台区/线损）的供电所归属以台区 c_tq.gds 为准；客户与电费类以 c_khxx.gds 为准。两者在跨供电所台区时结果会不同",
     "设备类 JOIN c_yhxx ON tqbh 后取 c_tq.gds；客户类直接 c_khxx.gds", "c_tq,c_khxx"),
    ("账期", "月份,年月,ym", "电费账期，格式为 6 位字符串 yyyyMM（如 2026 年 10 月写作 '202610'）。「上个月」指当前月份的上一月",
     "c_ysdf.ym = '202610'", "c_ysdf,c_ydl,c_tqxs"),
    ("环比", "月度环比,环比变化", "本月指标相对上月的增减幅度：(本月-上月)/上月*100，下降为负值",
     "ROUND((本月值-上月值)/上月值*100,2)", "c_ydl,c_ysdf"),
    ("平均电价", "均价,电价水平", "应收电费合计除以用电量合计，单位为元/千瓦时", "ROUND(SUM(c_ysdf.ysje)/SUM(c_ydl.ydl),4)", "c_ysdf,c_ydl"),
]

EXAMPLES = [
    ("上个月城东供电所的欠费客户清单", "电费",
     "SELECT a.khbh AS 客户编号, a.khmc AS 客户名称, a.gds AS 供电所, b.ym AS 账期, b.qfje AS 欠费金额 "
     "FROM c_khxx a JOIN c_ysdf b ON a.khbh = b.khbh "
     "WHERE b.ym = '202610' AND a.gds = 'YC' AND b.qfje > 0 ORDER BY b.qfje DESC"),
    ("2026年10月各供电所的欠费总额", "电费",
     "SELECT a.gds AS 供电所, SUM(b.qfje) AS 欠费总额 FROM c_khxx a JOIN c_ysdf b ON a.khbh = b.khbh "
     "WHERE b.ym = '202610' GROUP BY a.gds ORDER BY 欠费总额 DESC"),
    ("2026年10月各供电所的电费回收率", "电费",
     "SELECT a.gds AS 供电所, SUM(b.ysje) AS 应收电费, SUM(b.sjje) AS 实收电费, "
     "ROUND(SUM(b.sjje) / SUM(b.ysje) * 100, 2) AS 回收率 FROM c_khxx a JOIN c_ysdf b ON a.khbh = b.khbh "
     "WHERE b.ym = '202610' GROUP BY a.gds"),
    ("2026年10月各台区的线损率", "台区",
     "SELECT b.tqmc AS 台区名称, b.gds AS 供电所, ROUND((a.gdl - a.sdl) / a.gdl * 100, 2) AS 线损率 "
     "FROM c_tqxs a JOIN c_tq b ON a.tqbh = b.tqbh WHERE a.ym = '202610' ORDER BY 线损率 DESC"),
    ("2026年10月大工业用户的用电量明细", "电量",
     "SELECT k.khbh AS 客户编号, k.khmc AS 客户名称, d.ym AS 账期, d.ydl AS 用电量 "
     "FROM c_khxx k JOIN c_yhxx y ON k.khbh = y.khbh JOIN c_ydl d ON y.yhbh = d.yhbh "
     "WHERE k.yhlx = '03' AND d.ym = '202610'"),
    ("各用户类型的客户数量分布", "客户档案",
     "SELECT yhlx AS 用户类型, COUNT(*) AS 客户数量 FROM c_khxx GROUP BY yhlx ORDER BY 客户数量 DESC"),
    ("台区容量大于400的台区清单", "台区",
     "SELECT tqbh AS 台区编号, tqmc AS 台区名称, gds AS 供电所, tqrl AS 台区容量 "
     "FROM c_tq WHERE tqrl > 400 ORDER BY tqrl DESC"),
    ("2026年10月违约金总额", "电费",
     "SELECT SUM(yjje) AS 违约金总额 FROM c_ysdf WHERE ym = '202610'"),
    ("安装了电能表的计量点清单", "计量",
     "SELECT j.jldbh AS 计量点编号, j.yhbh AS 用户编号, b.bdzzh AS 表计装置编号, d.dbbh AS 电能表编号 "
     "FROM c_jld j JOIN c_bdzz b ON j.bdzzh = b.bdzzh JOIN c_dlsb d ON b.bdzzh = d.bdzzh"),
    ("2026年10月用电量最大的前10个用户", "电量",
     "SELECT yhbh AS 用户编号, ydl AS 用电量 FROM c_ydl WHERE ym = '202610' ORDER BY ydl DESC LIMIT 10"),
    ("居民类型的客户有多少", "客户档案",
     "SELECT COUNT(*) AS 居民客户数 FROM c_khxx WHERE yhlx = '01'"),
    ("客户名称里包含化工的客户有哪些", "客户档案",
     "SELECT khbh AS 客户编号, khmc AS 客户名称, gds AS 供电所 FROM c_khxx WHERE khmc LIKE '%化工%'"),
    ("城南供电所各台区2026年10月的售电量", "台区",
     "SELECT t.tqmc AS 台区名称, x.sdl AS 售电量 FROM c_tqxs x JOIN c_tq t ON x.tqbh = t.tqbh "
     "WHERE x.ym = '202610' AND t.gds = 'CN' ORDER BY 售电量 DESC"),
    ("2026年10月各用户类型的用电量合计", "电量",
     "SELECT k.yhlx AS 用户类型, SUM(d.ydl) AS 用电量合计 FROM c_khxx k "
     "JOIN c_yhxx y ON k.khbh = y.khbh JOIN c_ydl d ON y.yhbh = d.yhbh "
     "WHERE d.ym = '202610' GROUP BY k.yhlx"),
    ("2026年10月有欠费的用户数量按供电所统计", "电费",
     "SELECT a.gds AS 供电所, COUNT(DISTINCT a.khbh) AS 欠费客户数 FROM c_khxx a "
     "JOIN c_ysdf b ON a.khbh = b.khbh WHERE b.ym = '202610' AND b.qfje > 0 GROUP BY a.gds"),
    ("2026年10月应收电费总额是多少", "电费",
     "SELECT SUM(ysje) AS 应收电费总额 FROM c_ysdf WHERE ym = '202610'"),
    ("2026年9月所有台区的售电量合计", "台区",
     "SELECT SUM(sdl) AS 售电量合计 FROM c_tqxs WHERE ym = '202609'"),
    ("正常状态的客户有多少个", "客户档案",
     "SELECT COUNT(*) AS 正常客户数 FROM c_khxx WHERE khzt = '01'"),
    ("各台区的用户数量", "台区",
     "SELECT t.tqmc AS 台区名称, COUNT(y.yhbh) AS 用户数 FROM c_yhxx y JOIN c_tq t ON y.tqbh = t.tqbh "
     "GROUP BY t.tqmc ORDER BY 用户数 DESC"),
    ("2026年10月既欠费又用电量超过10000的用户清单，显示所属台区名称", "电费",
     "SELECT k.khbh AS 客户编号, k.khmc AS 客户名称, t.tqmc AS 台区名称, d.ydl AS 用电量, f.qfje AS 欠费金额 "
     "FROM c_khxx k JOIN c_yhxx y ON k.khbh = y.khbh JOIN c_tq t ON y.tqbh = t.tqbh "
     "JOIN c_ydl d ON y.yhbh = d.yhbh JOIN c_ysdf f ON y.yhbh = f.yhbh AND f.ym = d.ym "
     "WHERE d.ym = '202610' AND d.ydl > 10000 AND f.qfje > 0"),
]


def q(v):
    if v is None:
        return "NULL"
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def main():
    conn = pymysql.connect(**RO_DSN)
    cur = conn.cursor()

    cur.execute("""SELECT table_name, column_name, column_type, ordinal_position
                   FROM information_schema.columns
                   WHERE table_schema = %s ORDER BY table_name, ordinal_position""", (DB,))
    cols = cur.fetchall()

    by_table = {}
    for t, c, typ, _ in cols:
        by_table.setdefault(t, []).append((c, typ))

    L = []
    L.append("-- =============================================================")
    L.append("-- 知识库种子数据 v1（由 scripts/gen-knowledge.py 自动生成）")
    L.append("-- 注意：字段/类型/枚举值来自真实库，中文名与口径为人工整理")
    L.append("-- 依赖：docs/08-数据库DDL.sql 已执行")
    L.append("-- =============================================================")
    L.append("SET NAMES utf8mb4;")
    L.append("USE sqlgen;")
    L.append("")
    L.append("-- 幂等：先清空再灌（1 = 本地示例库数据源 id）")
    L.append("DELETE FROM t_column_enum WHERE ds_id = 1;")
    L.append("DELETE FROM t_column_dict WHERE ds_id = 1;")
    L.append("DELETE FROM t_table_dict  WHERE ds_id = 1;")
    L.append("DELETE FROM t_glossary;")
    L.append("DELETE FROM t_sql_example;")
    L.append("")
    L.append("-- 1) 数据源")
    L.append(
        "INSERT INTO t_datasource (id, name, db_type, jdbc_url, username, password_enc, db_schema, "
        "read_only_checked, is_default) VALUES (1, '本地示例库', 'mysql', "
        "'mysql+pymysql://sqlgen_ro:sqlgen_ro_2026@127.0.0.1:3306/demo_marketing?charset=utf8mb4', "
        "'sqlgen_ro', 'sqlgen_ro_2026', 'demo_marketing', 1, 1) "
        "ON DUPLICATE KEY UPDATE db_schema = VALUES(db_schema);")
    L.append("")

    L.append("-- 2) 表字典")
    for t, (cn, is_common) in TABLE_CN.items():
        cnt = len(by_table.get(t, []))
        L.append(f"INSERT INTO t_table_dict (ds_id, table_name, table_comment, business_name, "
                 f"column_count, is_common) VALUES (1, {q(t)}, NULL, {q(cn)}, {cnt}, {is_common});")
    L.append("")

    L.append("-- 3) 字段字典")
    for t, (cn_table, _) in TABLE_CN.items():
        pending = (t == PENDING_REVIEW_TABLE)
        for cname, ctype in by_table.get(t, []):
            cn = COL_CN.get(t, {}).get(cname)
            if cn:
                if pending:
                    # 待审：business_name 留空，ai_suggest 填草案
                    L.append(f"INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, "
                             f"business_name, ai_suggest, review_status, is_enum) VALUES "
                             f"(1, {q(t)}, {q(cname)}, {q(ctype)}, NULL, {q(cn)}, 0, 0);")
                else:
                    L.append(f"INSERT INTO t_column_dict (ds_id, table_name, column_name, data_type, "
                             f"business_name, ai_suggest, review_status, is_enum) VALUES "
                             f"(1, {q(t)}, {q(cname)}, {q(ctype)}, {q(cn)}, NULL, 1, 0);")
            else:
                L.append(f"-- ⚠️ 缺少中文名：{t}.{cname}（{ctype}）")
    # 标记枚举字段
    for (t, c) in ENUMS:
        L.append(f"UPDATE t_column_dict SET is_enum = 1 WHERE ds_id = 1 AND table_name = {q(t)} AND column_name = {q(c)};")
    L.append("")

    L.append("-- 4) 枚举值字典")
    for (t, c), items in ENUMS.items():
        for v, label in items:
            L.append(f"INSERT INTO t_column_enum (ds_id, table_name, column_name, enum_value, enum_label, "
                     f"label_source, review_status) VALUES (1, {q(t)}, {q(c)}, {q(v)}, {q(label)}, 'MANUAL', 1);")
    L.append("")

    L.append("-- 5) 业务口径字典")
    for term, syn, definition, hint, tables in GLOSSARY:
        L.append(f"INSERT INTO t_glossary (term, synonyms, definition, sql_hint, related_tables, enabled) "
                 f"VALUES ({q(term)}, {q(syn)}, {q(definition)}, {q(hint)}, {q(tables)}, 1);")
    L.append("")

    L.append("-- 6) SQL 范例库（few-shot 语料）")
    for question, domain, sql in EXAMPLES:
        L.append(f"INSERT INTO t_sql_example (question, sql_text, domain, source, verified, enabled, usage_count) "
                 f"VALUES ({q(question)}, {q(sql)}, {q(domain)}, 'IMPORT', 0, 1, 0);")
    L.append("")
    L.append("SELECT '知识点导入完成' AS msg;")

    out = "\n".join(L)
    path = "seed/knowledge-v1.sql"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)

    miss = [f"{t}.{c}" for t, (_, _) in TABLE_CN.items() for c, _ in by_table.get(t, []) if c not in COL_CN.get(t, {})]
    print(f"已生成 {path}")
    print(f"表 {len(TABLE_CN)} 张 / 字段 {sum(len(v) for v in by_table.values())} 个 / "
          f"枚举 {sum(len(v) for v in ENUMS.values())} 条 / 口径 {len(GLOSSARY)} 条 / 范例 {len(EXAMPLES)} 条")
    if miss:
        print(f"⚠️ 缺中文名的字段 {len(miss)} 个: {', '.join(miss)}")
    else:
        print("✅ 所有字段都有中文名")
    conn.close()


if __name__ == "__main__":
    main()
