"""migrate_knowledge 单测（不连 MySQL、不执行导入 SQL）。

覆盖：
- 表/字段/代码字典行的构造规则（注释首句、归档表现表区分、枚举/生成列/废弃列标记、parent_value）
- 口径字典质量（≥10 条启用、欠费必须合并归档表）
- 范例库过滤（usableStrict、非其他域、不教 SELECT *）
- 评测集 30 题 + 难度分布 + 与 SQL 的一致性
- 生成 SQL 的安全性（只碰 ds_id=2、禁止 UPDATE/ds_id=1）与语法自检
"""

from types import SimpleNamespace

import pytest

from app.tools import migrate_knowledge as K


# ---------------------------------------------------------------------------
# 注释/名字工具
# ---------------------------------------------------------------------------
def test_short_name_from_comment_rules():
    assert K.short_name_from_comment("用电客户:1) 依法与供电企业…") == "用电客户"
    assert K.short_name_from_comment("组织机构表") == "组织机构表"
    assert K.short_name_from_comment("1) 描述变压器的运行信息") is None
    assert K.short_name_from_comment(None) is None
    # \r\n 字面量要展开、压缩
    assert K.short_name_from_comment("抄表段:1) 说明\\r\\n2) 另一段") == "抄表段"


# ---------------------------------------------------------------------------
# 表字典
# ---------------------------------------------------------------------------
def test_build_table_rows_archive_suffix_and_comment_truncation():
    pool = {
        "tables": [
            {"tableName": "m_a_rcvbl_flow", "tableCn": "应收电费信息", "columnCount": 60, "source": "SQL+DDL"},
            {"tableName": "m_a_rcvbl_flow_arc", "tableCn": "应收电费信息", "columnCount": 60, "source": "SQL"},
            {"tableName": "cmo_todo_task", "tableCn": None, "columnCount": 10, "source": "SQL"},
        ]
    }
    long_remark = "应收电费信息:1) 用于记录电费应收数据。" + ("补充说明" * 200)
    tables_payload = {
        "tables": [
            {"tableName": "m_a_rcvbl_flow", "remark": long_remark, "tableCn": "应收电费信息", "columns": []}
        ]
    }
    raw_tables = [
        {"table_name": "m_a_rcvbl_flow", "table_comment": long_remark},
        {"table_name": "m_a_rcvbl_flow_arc", "table_comment": long_remark},
        {"table_name": "cmo_todo_task", "table_comment": None},
    ]
    rows = K.build_table_rows(pool, tables_payload, raw_tables)
    by_name = {r["table_name"]: r for r in rows}
    # 同注释的现表/归档表要能区分
    assert by_name["m_a_rcvbl_flow"]["business_name"] == "应收电费信息（现表）"
    assert by_name["m_a_rcvbl_flow_arc"]["business_name"] == "应收电费信息（归档）"
    # 长注释截 512
    assert len(by_name["m_a_rcvbl_flow"]["table_comment"]) <= 512
    # 没有表注释的表 business_name 为空，交给人工（不瞎猜）
    assert by_name["cmo_todo_task"]["business_name"] is None
    # 全部进核心池 + 来源保留
    assert all(r["pool_status"] == 1 for r in rows)
    assert by_name["m_a_rcvbl_flow"]["source"] == "SQL+DDL"


# ---------------------------------------------------------------------------
# 字段字典
# ---------------------------------------------------------------------------
def test_build_column_rows_flags_enum_generated_deprecated():
    pool = {"tables": [{"tableName": "m_c_cons", "columnCount": 4}]}
    raw_columns = [
        {"table_name": "m_c_cons", "column_name": "elec_type_code", "ordinal_position": 1,
         "column_type": "varchar(8)", "is_nullable": "YES", "column_comment": "用电类别分类:引用代码类集"},
        {"table_name": "m_c_cons", "column_name": "unknown_code", "ordinal_position": 2,
         "column_type": "varchar(8)", "is_nullable": "YES", "column_comment": "某个代码"},
        {"table_name": "m_c_cons", "column_name": "cons_tail_no", "ordinal_position": 3,
         "column_type": "varchar(16)", "is_nullable": "YES", "column_comment": "用户尾号"},
        {"table_name": "m_c_cons", "column_name": "ps_volt", "ordinal_position": 4,
         "column_type": "varchar(24)", "is_nullable": "YES",
         "column_comment": "原电压等级，已被VOLT_CODE代替，此字段暂时不删除"},
        {"table_name": "m_c_cons", "column_name": "no_comment", "ordinal_position": 5,
         "column_type": "int(11)", "is_nullable": "YES", "column_comment": None},
    ]
    sql_payload = {
        "units": [{
            "statements": [{
                "usable": True,
                "sql": "left join m_p_code p on p.code_type='elecTypeCode' and p.value=c.elec_type_code",
            }]
        }]
    }
    codes_payload = {"codes": [{"codeType": "elecTypeCode", "value": "100", "name": "大工业用电"}]}
    ddl_tables = [
        SimpleNamespace(
            table_name="m_c_cons",
            columns=[SimpleNamespace(name="cons_tail_no", definition="varchar(16) GENERATED ALWAYS AS (...)")],
        )
    ]
    rows = K.build_column_rows(pool, {}, raw_columns, sql_payload, codes_payload, ddl_tables)
    by_name = {r["column_name"]: r for r in rows}
    assert by_name["elec_type_code"]["is_enum"] == 1
    assert by_name["elec_type_code"]["review_status"] == 1
    assert by_name["elec_type_code"]["business_name"] == "用电类别分类"
    assert by_name["unknown_code"]["is_enum"] == 0
    assert by_name["cons_tail_no"]["is_generated"] == 1
    assert by_name["ps_volt"]["is_deprecated"] == 1
    assert by_name["no_comment"]["review_status"] == 0
    assert by_name["no_comment"]["business_name"] is None
    # 数据以生产库 dump 为准
    assert by_name["elec_type_code"]["data_type"] == "varchar(8)"


def test_build_column_rows_enum_by_camel_case_fallback():
    """没有出现在 SQL join 里的 _code 字段，按 camelCase 命中 codes 也要标枚举。"""
    pool = {"tables": [{"tableName": "t", "columnCount": 1}]}
    raw_columns = [
        {"table_name": "t", "column_name": "status_code", "ordinal_position": 1,
         "column_type": "varchar(8)", "is_nullable": "YES", "column_comment": "状态"},
    ]
    codes_payload = {"codes": [{"codeType": "statusCode", "value": "0", "name": "正常"}]}
    rows = K.build_column_rows(pool, {}, raw_columns, {"units": []}, codes_payload, [])
    assert rows[0]["is_enum"] == 1


# ---------------------------------------------------------------------------
# 代码字典
# ---------------------------------------------------------------------------
def test_build_code_rows_parent_value_resolution():
    codes_payload = {"codes": [{"codeType": "elecTypeCode", "value": "905", "name": "政策性交叉补贴"}]}
    raw_codes = [
        {"id": "P1", "code_type": "elecTypeCode", "value": "900", "p_code": None,
         "name": "父级", "take_effect_flag": 1},
        {"id": "C1", "code_type": "elecTypeCode", "value": "905", "p_code": "P1",
         "name": "政策性交叉补贴", "take_effect_flag": 1},
    ]
    rows = K.build_code_rows(codes_payload, raw_codes)
    assert rows == [{
        "code_type": "elecTypeCode",
        "code_value": "905",
        "code_name": "政策性交叉补贴",
        "parent_value": "900",
        "source": "SYNC",
        "review_status": 1,
    }]


# ---------------------------------------------------------------------------
# 口径字典
# ---------------------------------------------------------------------------
def test_glossary_quality_requirements():
    enabled = [g for g in K.GLOSSARY_ENTRIES if g["enabled"]]
    disabled = [g for g in K.GLOSSARY_ENTRIES if not g["enabled"]]
    assert len(enabled) >= 10
    assert disabled, "必须有拿不准的条目标记 enabled=0 交甲方确认"
    terms = [g["term"] for g in K.GLOSSARY_ENTRIES]
    assert len(terms) == len(set(terms)), "口径术语不能重复"
    for item in K.GLOSSARY_ENTRIES:
        assert item["definition"].strip(), item["term"]
        assert item["sql_hint"].strip(), item["term"]

    by_term = {g["term"]: g for g in K.GLOSSARY_ENTRIES}
    # 核心口径：欠费/应收必须写清“现表 + 归档表 UNION ALL”
    for term in ("欠费", "应收电费", "现表与归档表合并"):
        text = by_term[term]["definition"] + by_term[term]["sql_hint"]
        assert "m_a_rcvbl_flow_arc" in text
        assert "union all" in text.lower()
    # 枚举以库为准的提醒
    assert "905" in by_term["用电类别"]["definition"]
    assert "不是 DDL 注释" in by_term["用电类别"]["definition"]


# ---------------------------------------------------------------------------
# 范例库 / 评测集
# ---------------------------------------------------------------------------
def test_build_example_rows_filter_and_humanize():
    sql_payload = {
        "units": [
            {
                "id": 1,
                "section": "达州欠费报表.sql",
                "question": "达州欠费报表",
                "domain": "电费",
                "reconstructed": False,
                "statements": [{
                    "index": 1, "usable": True, "usableStrict": True,
                    "sql": "select c.cons_no from m_c_cons c where c.org_no like '5100150%'",
                    "tablesUsed": ["m_c_cons"],
                }],
            },
            {
                "id": 2,
                "section": "某查询.sql",
                "question": "某查询",
                "domain": "电费",
                "reconstructed": True,
                "statements": [{"index": 1, "usable": True, "usableStrict": False,
                                "sql": "select 1 from m_c_cons", "tablesUsed": ["m_c_cons"]}],
            },
            {
                "id": 3,
                "section": "全表查询.sql",
                "question": "全表查询",
                "domain": "客户档案",
                "reconstructed": False,
                "statements": [{"index": 1, "usable": True, "usableStrict": True,
                                "sql": "select * from m_c_cons", "tablesUsed": ["m_c_cons"]}],
            },
            {
                "id": 4,
                "section": "权限查询.sql",
                "question": "权限查询",
                "domain": "其他",
                "reconstructed": False,
                "statements": [{"index": 1, "usable": True, "usableStrict": True,
                                "sql": "select * from ac_role", "tablesUsed": ["ac_role"]}],
            },
        ]
    }
    rows = K.build_example_rows(sql_payload, [])
    assert len(rows) == 1
    row = rows[0]
    assert row["source"] == "IMPORT" and row["verified"] == 0 and row["enabled"] == 1
    assert "达州" in row["question"]
    assert row["tables_used"] == "m_c_cons"


@pytest.mark.skipif(not (K.IMPORT_DIR / "sql-candidates.json").exists(), reason="M1 产物不存在")
def test_build_eval_questions_with_real_products():
    data = K.load_inputs()
    pool_names = {t["tableName"].lower() for t in data["pool"]["tables"]}
    questions, errors = K.build_eval_questions(data["sql"], data["drafts"], pool_names)
    assert errors == []
    assert len(questions) == 30
    counts = {level: sum(1 for q in questions if q["difficulty"] == level) for level in ("EASY", "MEDIUM", "HARD")}
    assert counts == {"EASY": 10, "MEDIUM": 12, "HARD": 8}
    # 重点题必须考到欠费合并归档表
    hard = next(q for q in questions if q["difficulty"] == "HARD" and "欠费" in q["question"])
    assert "union all" in hard["mustContain"]


# ---------------------------------------------------------------------------
# 生成 SQL 的安全性 / 语法 / 幂等
# ---------------------------------------------------------------------------
def _tiny_payload():
    table_rows = [{
        "table_name": "m_c_cons", "table_comment": "用电客户说明", "business_name": "用电客户",
        "column_count": 57, "is_common": 0, "pool_status": 1, "source": "SQL+DDL",
    }]
    column_rows = [{
        "table_name": "m_c_cons", "column_name": "id", "data_type": "bigint(20)",
        "column_comment": "本实体记录的唯一标识", "business_name": "本实体记录的唯一标识",
        "ai_suggest": None, "review_status": 1, "is_enum": 0, "source": "SYNC",
        "is_generated": 0, "is_deprecated": 0,
    }]
    code_rows = [{
        "code_type": "elecTypeCode", "code_value": "100", "code_name": "大工业用电",
        "parent_value": None, "source": "SYNC", "review_status": 1,
    }]
    glossary_rows = [{
        "term": "欠费", "synonyms": "欠缴", "definition": "应收-实收", "sql_hint": "SUM(rcvbl_amt-rcved_amt)",
        "related_tables": "m_a_rcvbl_flow,m_a_rcvbl_flow_arc", "enabled": 1,
    }]
    example_rows = [{
        "question": "查欠费", "sql_text": "select 1", "tables_used": "m_a_rcvbl_flow",
        "domain": "电费", "source": "IMPORT", "verified": 0, "enabled": 1,
        "usage_count": 0, "created_by": "test",
    }]
    counts = {"tables": 1, "columns": 1, "codes": 1, "glossary": 1, "examples": 1, "eval": 30}
    return table_rows, column_rows, code_rows, glossary_rows, example_rows, counts


def test_build_sql_is_safe_and_parseable():
    table_rows, column_rows, code_rows, glossary_rows, example_rows, counts = _tiny_payload()
    sql = K.build_sql(table_rows, column_rows, code_rows, example_rows, glossary_rows, counts)
    assert K.validate_sql_safety(sql) == []
    assert K.validate_sql_parse(sql) == []
    # 幂等：表/字段/代码 upsert；口径/范例 ds_id=2 先删后插
    assert "ON DUPLICATE KEY UPDATE" in sql
    assert "DELETE FROM `t_glossary` WHERE `ds_id` = 2;" in sql
    assert "DELETE FROM `t_sql_example` WHERE `ds_id` = 2;" in sql
    assert "START TRANSACTION;" in sql and "COMMIT;" in sql
    # 每条 INSERT 都必须带 ds_id（只有写成多行 VALUES 的形式）
    assert sql.count("INSERT INTO") == 6  # t_datasource + 5 张知识库表
    assert "`ds_id`, `table_name`" in sql


def test_validate_sql_safety_catches_demo_touch():
    bad = "UPDATE t_table_dict SET pool_status=1 WHERE ds_id = 1;\n"
    errors = K.validate_sql_safety(bad)
    assert any("ds_id = 1" in e for e in errors)
    assert any("UPDATE" in e for e in errors)

    missing_cleanup = "INSERT INTO `t_glossary` (`ds_id`,`term`) VALUES (2,'x');"
    assert any("t_glossary" in e for e in K.validate_sql_safety(missing_cleanup))


def test_build_org_sql_optional():
    raw_org = [
        {"id": "510", "name": "集团", "pid": None},
        {"id": "5100150", "name": "达州电力集团", "pid": "510"},
    ]
    sql = K.build_org_sql(raw_org, [])
    assert "`code_type` = 'ORG'" in sql
    assert "DELETE FROM `t_code_dict` WHERE `ds_id` = 2 AND `code_type` = 'ORG';" in sql
    assert "(2, 'ORG', '510', '集团', NULL, 'SYNC', 1)" in sql
    assert K.validate_sql_parse(sql) == []


@pytest.mark.skipif(not (K.IMPORT_DIR / "sql-candidates.json").exists(), reason="M1 产物不存在")
def test_generate_all_dry_run_self_check():
    manifest = K.generate_all(dry_run=True)
    assert manifest["counts"] == {
        "tables": 84, "columns": 2473, "codes": 2243, "glossary": 30, "examples": 35, "eval": 30,
    }
    assert manifest["selfCheck"] == {"sqlErrors": [], "sqlParseErrors": [], "evalErrors": []}
    assert manifest["eval"]["difficulty"] == {"EASY": 10, "MEDIUM": 12, "HARD": 8}
    assert len(manifest["glossary"]["disabled"]) == 4
