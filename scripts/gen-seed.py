# -*- coding: utf-8 -*-
"""
生成"假营销库" demo-marketing.sql
------------------------------------------------
设计要点（刻意这么做，不是偷懒）：
1. 表名/字段名全部用拼音缩写（c_khxx / khbh / ysje），模拟真实电力营销系统
2. 不加任何 COMMENT —— 因为甲方库里的真实情况就是"基本没注释"
3. 数据自洽：外键能关联上，金额=应收-实收=欠费，电费≈用电量×电价
4. 固定随机种子，每次生成结果一样
"""
import os
import random

random.seed(20261112)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "seed", "demo-marketing.sql")

GDS = [("YC", "城东"), ("CN", "城南"), ("XC", "新城"), ("BH", "滨海"), ("LA", "临安")]
YHLX = [("01", "居民", 0.60, 0.53), ("02", "商业", 0.20, 0.80),
        ("03", "大工业", 0.10, 0.65), ("04", "一般工商业", 0.07, 0.72),
        ("05", "农业生产", 0.03, 0.45)]
YM_LIST = ["202605", "202606", "202607", "202608", "202609", "202610"]
KHZT = ["01", "01", "01", "01", "02", "03"]  # 多数正常

XING = list("赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜")
MING = ["伟", "芳", "娜", "敏", "静", "丽", "强", "磊", "军", "洋", "勇", "艳", "杰", "娟", "涛", "明", "超", "秀英", "桂英", "建华"]
HANGYE = ["机械", "纺织", "化工", "建材", "食品", "电子", "物流", "五金", "包装", "印染", "塑料", "电器"]


def q(v):
    if v is None:
        return "NULL"
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def num(v):
    return "NULL" if v is None else f"{v:.2f}" if isinstance(v, float) else str(v)


# ---------- 生成数据 ----------
n_tq = 24
taiqu = []
for i in range(n_tq):
    g = GDS[i % len(GDS)]
    taiqu.append({
        "tqbh": f"TQ{i + 1:04d}",
        "tqmc": f"{g[1]}{i // len(GDS) + 1}号台区",
        "gds": g[0],
        "tqrl": random.choice([200, 315, 400, 500, 630, 800]),
        "tqzt": "01",
    })

n_kh = 240
kehu, yonghu = [], []
for i in range(n_kh):
    lx = random.choices(YHLX, weights=[x[2] for x in YHLX])[0]
    gds = random.choice(GDS)[0]
    tq = random.choice([t for t in taiqu if t["gds"] == gds])
    khbh = f"37{i + 1:08d}"
    yhbh = f"38{i + 1:08d}"
    gds_label = dict(GDS)[gds]
    if lx[0] == "01":
        khmc = random.choice(XING) + random.choice(MING)
    else:
        khmc = f"宁波{gds_label}{random.choice(HANGYE)}" + random.choice(["有限公司", "股份有限公司", "厂"])
    kehu.append({
        "khbh": khbh, "khmc": khmc, "gds": gds, "yhlx": lx[0],
        "khzt": random.choice(KHZT),
        "lxdh": "1" + random.choice(["3", "5", "7", "8", "9"]) + "".join(random.choice("0123456789") for _ in range(9)),
        "dz": f"浙江省宁波市{gds_label}街道{random.randint(1, 200)}号",
        "lrrq": f"20{random.randint(15, 25)}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
        "bz": None,
    })
    yonghu.append({
        "yhbh": yhbh, "khbh": khbh, "yhmc": khmc,
        "yhzt": "01" if random.random() > 0.08 else "03",
        "bdrq": f"20{random.randint(15, 25)}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
        "tqbh": tq["tqbh"],
        "dz": f"浙江省宁波市{gds_label}街道{random.randint(1, 200)}号",
        "_djl": lx[3],
    })

jld, bdzz, dianbiao = [], [], []
for i, y in enumerate(yonghu):
    jldbh = f"JL{i + 1:06d}"
    bdzzh = f"BD{i + 1:06d}"
    jld.append({"jldbh": jldbh, "yhbh": y["yhbh"], "bdzzh": bdzzh,
                "jldzt": "01", "jldlx": random.choice(["01", "02"])})
    bdzz.append({"bdzzh": bdzzh, "jldbh": jldbh,
                 "sbxh": random.choice(["DTSD341", "DSSD331", "DTZ341", "DTSD1352"]),
                 "anzrq": f"20{random.randint(19, 24)}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
                 "bzzt": "01", "bz": None})
    dianbiao.append({"dbbh": f"{random.randint(10**11, 10**12 - 1)}", "bdzzh": bdzzh,
                     "bl": random.choice([1, 1, 1, 20, 40, 80]),
                     "zzcs": random.choice([200, 400, 800, 1200, 2400]),
                     "jjrq": f"20{random.randint(20, 25)}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
                     "zt": "01"})

ysdf, ydl = [], []
for y in yonghu:
    lx = next(x for x in YHLX if x[0] == next(k["yhlx"] for k in kehu if k["khbh"] == y["khbh"]))
    for ym in YM_LIST:
        kwh = round(random.uniform(*{
            "01": (60, 520), "02": (800, 6000), "03": (30000, 260000),
            "04": (1500, 12000), "05": (300, 3000)}[lx[0]]), 2)
        ysje = round(kwh * lx[3], 2)
        r = random.random()
        if r < 0.30:                      # 30% 有欠费
            qfje = round(ysje * random.uniform(0.15, 1.0), 2)
            sjje = round(ysje - qfje, 2)
            yjje = round(qfje * 0.0005 * random.randint(5, 60), 2)
        else:
            qfje, sjje, yjje = 0.00, ysje, 0.00
        ysdf.append({"khbh": y["khbh"], "yhbh": y["yhbh"], "ym": ym,
                     "ysje": ysje, "sjje": sjje, "qfje": qfje, "yjje": yjje})
        ydl.append({"yhbh": y["yhbh"], "ym": ym, "ydl": kwh, "dj": lx[3]})

tqxs = []
for t in taiqu:
    for ym in YM_LIST:
        gdl = round(random.uniform(5000, 120000), 2)
        xsdl = round(gdl * random.uniform(0.02, 0.09), 2)
        tqxs.append({"tqbh": t["tqbh"], "ym": ym, "gdl": gdl,
                     "sdl": round(gdl - xsdl, 2), "xsdl": xsdl})

# ---------- 输出 SQL ----------
L = []
L.append("-- 假营销库（demo_marketing）：表名字段名均为拼音缩写，刻意不加中文注释")
L.append("-- 生成脚本: scripts/gen-seed.py  固定随机种子 20261112")
L.append("SET NAMES utf8mb4;")
L.append("CREATE DATABASE IF NOT EXISTS demo_marketing DEFAULT CHARACTER SET utf8mb4;")
L.append("USE demo_marketing;")
L.append("")

ddl = {
"c_khxx": """CREATE TABLE c_khxx (
  khbh    VARCHAR(32)  NOT NULL PRIMARY KEY,
  khmc    VARCHAR(128) NOT NULL,
  gds     VARCHAR(8)   NOT NULL,
  yhlx    VARCHAR(4)   NOT NULL,
  khzt    VARCHAR(4)   NOT NULL,
  lxdh    VARCHAR(32),
  dz      VARCHAR(255),
  lrrq    DATE,
  bz      VARCHAR(255)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
"c_yhxx": """CREATE TABLE c_yhxx (
  yhbh    VARCHAR(32)  NOT NULL PRIMARY KEY,
  khbh    VARCHAR(32)  NOT NULL,
  yhmc    VARCHAR(128) NOT NULL,
  yhzt    VARCHAR(4)   NOT NULL,
  bdrq    DATE,
  tqbh    VARCHAR(32)  NOT NULL,
  dz      VARCHAR(255),
  KEY idx_khbh (khbh), KEY idx_tqbh (tqbh)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
"c_jld": """CREATE TABLE c_jld (
  jldbh   VARCHAR(32) NOT NULL PRIMARY KEY,
  yhbh    VARCHAR(32) NOT NULL,
  bdzzh   VARCHAR(32) NOT NULL,
  jldzt   VARCHAR(4)  NOT NULL,
  jldlx   VARCHAR(4)  NOT NULL,
  KEY idx_yhbh (yhbh)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
"c_bdzz": """CREATE TABLE c_bdzz (
  bdzzh   VARCHAR(32) NOT NULL PRIMARY KEY,
  jldbh   VARCHAR(32) NOT NULL,
  sbxh    VARCHAR(64) NOT NULL,
  anzrq   DATE,
  bzzt    VARCHAR(4)  NOT NULL,
  bz      VARCHAR(255),
  KEY idx_jldbh (jldbh)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
"c_dlsb": """CREATE TABLE c_dlsb (
  dbbh    VARCHAR(32) NOT NULL PRIMARY KEY,
  bdzzh   VARCHAR(32) NOT NULL,
  bl      INT         NOT NULL,
  zzcs    INT         NOT NULL,
  jjrq    DATE,
  zt      VARCHAR(4)  NOT NULL,
  KEY idx_bdzzh (bdzzh)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
"c_ysdf": """CREATE TABLE c_ysdf (
  id      BIGINT       NOT NULL AUTO_INCREMENT PRIMARY KEY,
  khbh    VARCHAR(32)  NOT NULL,
  yhbh    VARCHAR(32)  NOT NULL,
  ym      VARCHAR(6)   NOT NULL,
  ysje    DECIMAL(16,2) NOT NULL,
  sjje    DECIMAL(16,2) NOT NULL,
  qfje    DECIMAL(16,2) NOT NULL,
  yjje    DECIMAL(16,2) NOT NULL DEFAULT 0,
  KEY idx_khbh (khbh), KEY idx_yhbh (yhbh), KEY idx_ym (ym)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
"c_ydl": """CREATE TABLE c_ydl (
  id      BIGINT       NOT NULL AUTO_INCREMENT PRIMARY KEY,
  yhbh    VARCHAR(32)  NOT NULL,
  ym      VARCHAR(6)   NOT NULL,
  ydl     DECIMAL(16,2) NOT NULL,
  dj      DECIMAL(10,4) NOT NULL,
  KEY idx_yhbh (yhbh), KEY idx_ym (ym)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
"c_tq": """CREATE TABLE c_tq (
  tqbh    VARCHAR(32)  NOT NULL PRIMARY KEY,
  tqmc    VARCHAR(128) NOT NULL,
  gds     VARCHAR(8)   NOT NULL,
  tqrl    DECIMAL(16,2) NOT NULL,
  tqzt    VARCHAR(4)   NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
"c_tqxs": """CREATE TABLE c_tqxs (
  id      BIGINT       NOT NULL AUTO_INCREMENT PRIMARY KEY,
  tqbh    VARCHAR(32)  NOT NULL,
  ym      VARCHAR(6)   NOT NULL,
  gdl     DECIMAL(16,2) NOT NULL,
  sdl     DECIMAL(16,2) NOT NULL,
  xsdl    DECIMAL(16,2) NOT NULL,
  UNIQUE KEY uk_tq_ym (tqbh, ym)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;""",
}

L.append("DROP TABLE IF EXISTS c_tqxs, c_tq, c_ydl, c_ysdf, c_dlsb, c_bdzz, c_jld, c_yhxx, c_khxx;")
L.append("")
for t in ["c_khxx", "c_yhxx", "c_jld", "c_bdzz", "c_dlsb", "c_ysdf", "c_ydl", "c_tq", "c_tqxs"]:
    L.append(ddl[t])
    L.append("")


def insert(table, rows, cols):
    if not rows:
        return
    L.append(f"INSERT INTO {table} ({', '.join(cols)}) VALUES")
    for i, r in enumerate(rows):
        vals = []
        for c in cols:
            v = r[c]
            vals.append(num(v) if isinstance(v, (int, float)) else q(v))
        L.append("(" + ", ".join(vals) + ")" + (";" if i == len(rows) - 1 else ","))
    L.append("")


insert("c_khxx", kehu, ["khbh", "khmc", "gds", "yhlx", "khzt", "lxdh", "dz", "lrrq", "bz"])
insert("c_yhxx", yonghu, ["yhbh", "khbh", "yhmc", "yhzt", "bdrq", "tqbh", "dz"])
insert("c_jld", jld, ["jldbh", "yhbh", "bdzzh", "jldzt", "jldlx"])
insert("c_bdzz", bdzz, ["bdzzh", "jldbh", "sbxh", "anzrq", "bzzt", "bz"])
insert("c_dlsb", dianbiao, ["dbbh", "bdzzh", "bl", "zzcs", "jjrq", "zt"])
insert("c_ysdf", ysdf, ["khbh", "yhbh", "ym", "ysje", "sjje", "qfje", "yjje"])
insert("c_ydl", ydl, ["yhbh", "ym", "ydl", "dj"])
insert("c_tq", taiqu, ["tqbh", "tqmc", "gds", "tqrl", "tqzt"])
insert("c_tqxs", tqxs, ["tqbh", "ym", "gdl", "sdl", "xsdl"])

L.append("-- 行数统计")
for t, rs in [("c_khxx", kehu), ("c_yhxx", yonghu), ("c_jld", jld), ("c_bdzz", bdzz),
              ("c_dlsb", dianbiao), ("c_ysdf", ysdf), ("c_ydl", ydl), ("c_tq", taiqu), ("c_tqxs", tqxs)]:
    L.append(f"-- {t}: {len(rs)} 行")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(L))

print(f"已生成: {OUT}")
print(f"表数 9，总行数 {len(kehu) + len(yonghu) + len(jld) + len(bdzz) + len(dianbiao) + len(ysdf) + len(ydl) + len(taiqu) + len(tqxs)}")
print(f"文件大小 {os.path.getsize(OUT) / 1024:.1f} KB")
