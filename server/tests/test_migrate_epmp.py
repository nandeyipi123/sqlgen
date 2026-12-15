"""migrate_epmp 解析器单测（不连 MySQL、不依赖生产库、不读真实数据文件）。

覆盖点（对应 task-10 要求 + 后续新增能力）：
- DDL：非 SQL 章节标题行、无 COMMENT 字段、注释含 \\r\\n 字面量、类型含括号、生成列、缺分号/IF NOT EXISTS
- SQL：内联 #/-- 注释吞代码检测与恢复、粘连多语句切分、注释清除、占位符/跨 schema 识别
- 产物构建：84 张表池选择、mock 建库脚本、枚举字典、组织树、评测题草案
"""

import pytest

from app.tools import migrate_epmp as M


# ---------------------------------------------------------------------------
# DDL 解析
# ---------------------------------------------------------------------------
DDL_SAMPLE = """
核心档案库
CREATE TABLE `m_c_cons` (
  `id` bigint(20) NOT NULL COMMENT '本实体记录的唯一标识，产生规则为流水号',
  `cons_no` varchar(12) DEFAULT NULL COMMENT '用电客户的外部标识,引用国家电网公司营销管理代码类集:5110.1  用电客户编号规则',
  `no_comment` varchar(8) DEFAULT NULL,
  `contract_cap` double(16,6) DEFAULT NULL COMMENT '合同容量:合同约定的本用户的容量',
  `fee` decimal(16,2) DEFAULT NULL COMMENT '费用',
  `cons_tail_no` varchar(16) GENERATED ALWAYS AS (right(`cons_no`,6)) VIRTUAL COMMENT '用户尾号',
  PRIMARY KEY (`id`) USING BTREE,
  KEY `idx_cons` (`cons_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COMMENT='用电客户:1) 依法与供电企业建立供用电关系的组织或个人称为用电客户，简称用户。\\r\\n2)第二个说明';

账务与缴费库
CREATE TABLE `m_r_sect` (
  `id` varchar(32) NOT NULL COMMENT 'ID',
  `name` varchar(50) DEFAULT NULL COMMENT '抄表段名称'
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COMMENT='抄表段'
"""


def test_parse_ddl_skips_non_sql_header_lines():
    """文件首行/表之间混有“核心档案库”“账务与缴费库”等章节标题，解析器必须跳过。"""
    tables = M.parse_ddl(DDL_SAMPLE)
    assert [t.table_name for t in tables] == ["m_c_cons", "m_r_sect"]
    assert tables[0].line == 3  # “核心档案库”在第 2 行，CREATE TABLE 在第 3 行
    assert tables[1].line > tables[0].line


def test_column_without_comment_has_no_cn():
    """无 COMMENT 字段：has_comment=False、cn=None、comment_raw=None。"""
    table = M.parse_ddl(DDL_SAMPLE)[0]
    col = next(c for c in table.columns if c.name == "no_comment")
    assert col.has_comment is False
    assert col.cn is None
    assert col.comment_raw is None
    assert col.is_enum is False


def test_comment_with_backslash_rn_literal():
    """表注释里的 \\r\\n 字面量：remark 里要展开压缩，comment_raw 保留原文。"""
    table = M.parse_ddl(DDL_SAMPLE)[0]
    assert table.table_cn == "用电客户"
    assert table.cn_source == "COMMENT_HEAD"
    assert "\\r" not in table.remark and "\\n" not in table.remark
    assert "第二个说明" in table.remark
    assert "\\r\\n" in table.comment_raw  # 原文保留，便于追溯


def test_type_with_parentheses_and_generated_column():
    """类型含括号（double(16,6)/decimal(16,2)）与生成列都必须正确解析。"""
    table = M.parse_ddl(DDL_SAMPLE)[0]
    by_name = {c.name: c for c in table.columns}
    assert by_name["contract_cap"].type == "double(16,6)"
    assert by_name["fee"].type == "decimal(16,2)"
    assert by_name["cons_tail_no"].type == "varchar(16)"
    assert "GENERATED" in by_name["cons_tail_no"].definition.upper()
    assert len(table.columns) == 6
    # 主键/索引不能被当成字段
    assert "PRIMARY" not in by_name


def test_if_not_exists_and_missing_final_semicolon():
    """CREATE TABLE 带 IF NOT EXISTS、文件末条缺分号也要能解析。"""
    text = (
        "CREATE TABLE IF NOT EXISTS `t_a` (\n"
        "  `id` int(11) NOT NULL COMMENT '主键',\n"
        "  PRIMARY KEY (`id`)\n"
        ") ENGINE=InnoDB DEFAULT CHARSET=utf8 COMMENT='表A'"
    )
    tables = M.parse_ddl(text)
    assert len(tables) == 1
    assert tables[0].table_name == "t_a"
    assert tables[0].column_count == 1


def test_table_cn_fallback_for_numbered_description():
    """表注释以 “1) 描述…” 开头时没有短名，按兜底映射取（标注 FALLBACK，可追溯）。"""
    cn, source = M.derive_table_cn("m_g_tran", "1) 描述变压器的运行信息及铭牌参数，包括变压器编码…")
    assert (cn, source) == ("变压器", "FALLBACK")
    # 没在兜底表里的表：返回 None，交给人工命名，不瞎猜
    assert M.derive_table_cn("some_unknown_table", "1) 描述某业务实体") == (None, "NEED_MANUAL")


def test_derive_column_cn_first_sentence():
    """字段中文名取首句：冒号/逗号/括号/枚举罗列都要截断。"""
    assert M.derive_column_cn("本实体记录的唯一标识，产生规则为流水号") == "本实体记录的唯一标识"
    assert M.derive_column_cn("合同容量:合同约定的本用户的容量") == "合同容量"
    assert M.derive_column_cn("检查周期(单位：月)：用于存放客户检查周期") == "检查周期"
    assert M.derive_column_cn("用户一种常用的分类方式 01 高压，02 低压") == "用户一种常用的分类方式"
    assert M.derive_column_cn(None) is None


def test_is_enum_name_suffixes():
    """isEnum 初判只看字段名后缀 _code/_flag/_mode/_status/_type。"""
    assert M.is_enum_name("elec_type_code")
    assert M.is_enum_name("online_buy_flag")
    assert M.is_enum_name("settle_mode")
    assert M.is_enum_name("status_code")
    assert M.is_enum_name("market_type")
    assert not M.is_enum_name("cons_no")
    assert not M.is_enum_name("id")


def test_build_schema_sql_keeps_structure_and_is_idempotent():
    """建库脚本：包含数据库创建、DROP IF EXISTS、原字段定义/注释/索引，且不丢类型。"""
    tables = M.parse_ddl(DDL_SAMPLE)
    sql = M.build_schema_sql(tables)
    assert "CREATE DATABASE IF NOT EXISTS `epmp_mock`" in sql
    assert "SET NAMES utf8mb4" in sql
    assert "DROP TABLE IF EXISTS `m_c_cons`" in sql
    assert "`contract_cap` double(16,6)" in sql
    assert "PRIMARY KEY" in sql
    assert "COMMENT='用电客户" in sql
    assert "GENERATED ALWAYS AS" in sql
    # 26 张表场景下脚本应能重复执行（幂等）：每张表都有自己的 DROP IF EXISTS
    for table in tables:
        assert f"DROP TABLE IF EXISTS `{table.table_name}`" in sql


# ---------------------------------------------------------------------------
# SQL 清洗 / 切分 / 分析
# ---------------------------------------------------------------------------
def test_inline_dash_comment_damage_detected_and_recovered():
    """单行化后 -- 注释吞掉同行 SQL：要能检测，并能在恢复后保留被吞的代码。"""
    raw = (
        "select a.id, -- 按月统计电价     "
        "MAX(CASE WHEN a.ym=202501 THEN 1 END) AS m1 from t a"
    )
    damages = M.detect_inline_comment_damage(raw)
    assert len(damages) == 1

    repaired = M.reconstruct_inline_comments(raw, {"t"}, "punct_first", "drop")
    assert "MAX(CASE WHEN" in repaired
    assert "-- 按月统计电价" not in repaired


def test_inline_hash_comment_removed_but_real_join_kept():
    """# 注释掉的 join 要被删掉，但注释段之后的真实 join 必须保留。"""
    raw = (
        "select a.id from t1 a #join t2 b on a.id=b.id #left join t3 c on c.id=a.id "
        "left join (select 1 as x) d on d.x=a.id left join t0 e on e.id=a.id"
    )
    repaired = M.reconstruct_inline_comments(raw, {"t0", "t1"}, "punct_first", "join_first")
    assert "#" not in repaired
    assert "left join (select" in repaired
    assert "t2 b" not in repaired or "join t2" not in repaired


def test_strip_sql_comments_reports_debug_residue():
    """#explain、被注释掉的 join、块注释要清除并逐条说明（不静默丢信息）。"""
    raw = "#explain\nselect a.id /* 注释掉的字段 */ from t a\n#join t2 b on a.id=b.id\nwhere a.id=1"
    cleaned, notes = M.strip_sql_comments(raw)
    assert "explain" not in cleaned.lower()
    assert "select a.id" in cleaned and "from t a" in cleaned
    assert any("#explain" in note for note in notes)
    assert any("join" in note for note in notes)


def test_split_sql_statements_glued_selects_without_semicolon():
    """两条 select 空格粘连且无分号：要切成 2 条；UNION ALL 属于同一条，不能误切。"""
    glued = "select 1 as a from dual    select 2 as b from dual"
    statements, notes, need_manual = M.split_sql_statements(glued)
    assert len(statements) == 2
    assert need_manual is False
    assert any("粘连" in note for note in notes)

    union_sql = "select 1 as a from dual union all select 2 as b from dual"
    statements2, _, _ = M.split_sql_statements(union_sql)
    assert len(statements2) == 1


def test_analyze_statement_tables_placeholders_cross_schema():
    """分析语句：表名抽取、BI 占位符、外部 schema 识别。"""
    info = M.analyze_statement(
        "select c.cons_no from m_c_cons c join ac_org o on c.org_no=o.id "
        "where c.org_no like concat({单位}, '%') and c.cons_no={户号}"
    )
    assert info["tablesUsed"] == ["m_c_cons", "ac_org"]
    assert info["isQuery"] is True
    assert set(info["placeholders"]) == {"单位", "户号"}

    tmp = M.analyze_statement("select * from tmp_prc.xls_cons_cap315 x")
    assert tmp["crossDbSchemas"] == ["tmp_prc"]
    assert tmp["usesCrossDb"] is True

    env = M.analyze_statement("select * from wj_pro_epmp.m_c_cons")
    assert env["crossDbSchemas"] == ["wj_pro_epmp"]
    assert env["tablesUsed"] == ["wj_pro_epmp.m_c_cons"]


def test_finalize_statement_blocking_reasons():
    """usable 判定：缺表池外/未试跑都要给出中文原因。"""
    info = M.analyze_statement("select a.id from m_c_cons a")
    M.finalize_statement(info, {"m_c_cons"}, db_checked=False)
    assert info["usable"] is False
    assert "--skip-db" in (info["usableReason"] or "")

    outside = M.analyze_statement("select x.id from tmp_prc.xls_cons_cap315 x")
    M.finalize_statement(outside, {"m_c_cons"}, db_checked=False)
    assert "表池外的表" in (outside["usableReason"] or "")


def test_prepare_mock_explain_sql_strips_only_environment_stuff():
    """试跑副本只去 wj_pro_epmp 前缀和索引提示；tmp_prc 等外部库保持原样（继续报错）。"""
    sql = "select * from wj_pro_epmp.m_c_cons force index(idx_x) where cons_no in (1)"
    text, notes = M.prepare_mock_explain_sql(sql, {"m_c_cons"})
    assert "wj_pro_epmp." not in text
    assert "force index" not in text.lower()
    assert len(notes) == 2

    external = "select * from tmp_prc.xls_org"
    text2, notes2 = M.prepare_mock_explain_sql(external, {"m_c_cons"})
    assert text2 == external
    assert notes2 == []


def test_classify_domain_by_question_keyword():
    """业务域启发式：文件名/问题里的强信号优先。"""
    assert M.classify_domain("达州欠费报表", "select * from m_a_rcvbl_flow", ["m_a_rcvbl_flow", "m_c_cons"]) == "电费"
    assert M.classify_domain("导出曲线数据-按用户", "select * from m_c_meter", ["m_c_meter"]) == "电量"
    assert M.classify_domain("用户抄表示数查询", "select * from m_c_meter_read", ["m_c_meter_read"]) == "计量"
    assert M.classify_domain("权限查询", "select * from ac_role", ["ac_role"]) == "其他"


# ---------------------------------------------------------------------------
# 产物构建（表池 / mock schema / 枚举 / 组织树 / 评测草案）
# ---------------------------------------------------------------------------
def _pool_row(name: str, used: bool = False, has_ddl: bool = False, pool: int = 0) -> dict:
    return {
        "tableName": name,
        "usedBySql": used,
        "hasDdl": has_ddl,
        "suggestedPool": pool,
        "tableCn": name,
        "columnCount": 3,
        "commentRate": 1.0,
        "usageCount": 1 if used else 0,
        "prefix": "m_c",
        "tableType": "BASE TABLE",
        "tableRows": 10,
        "family": "m_c_x",
        "familyUsedTableCount": 3,
    }


def test_select_mock_pool_is_strict_union_without_suggestions():
    """mock 表池 = SQL 用到 ∪ DDL 表，严格去重；suggestedPool=2 的建议表绝不进 mock。"""
    payload = {
        "tables": [
            _pool_row("m_c_cons", used=True, has_ddl=True),
            _pool_row("m_c_cons_prc", used=True),
            _pool_row("ac_org", has_ddl=True),
            _pool_row("m_suggested", pool=2),
        ]
    }
    names, sources = M.select_mock_pool(payload)
    assert names == ["ac_org", "m_c_cons", "m_c_cons_prc"]
    assert sources["m_c_cons"] == "SQL+DDL"
    assert sources["m_c_cons_prc"] == "SQL"
    assert sources["ac_org"] == "DDL"
    assert "m_suggested" not in names


def test_build_mock_schema_sql_from_dump_metadata():
    """从 dump 生成 84 张结构库脚本：类型/主键/字段注释/表注释/幂等/函数桩都要有。"""
    dumps = {
        "epmp_tables.json": [
            {"table_name": "t1", "table_type": "BASE TABLE", "table_comment": "测试表", "table_rows": 1}
        ],
        "epmp_columns.json": [
            {"table_name": "t1", "column_name": "id", "ordinal_position": 1,
             "column_type": "bigint(20)", "is_nullable": "NO", "column_comment": "主键"},
            {"table_name": "t1", "column_name": "name", "ordinal_position": 2,
             "column_type": "varchar(32)", "is_nullable": "YES", "column_comment": "名称\\r\\n说明"},
        ],
        "epmp_keys.json": [
            {"table_name": "t1", "index_name": "PRIMARY", "seq_in_index": 1, "column_name": "id"}
        ],
    }
    sql = M.build_mock_schema_sql(["t1"], dumps, [])
    assert "CREATE DATABASE IF NOT EXISTS `epmp_mock`" in sql
    assert "DROP TABLE IF EXISTS `t1`" in sql
    assert "CREATE TABLE `t1`" in sql
    assert "`id` bigint(20) NOT NULL" in sql
    assert "PRIMARY KEY (`id`)" in sql
    assert "COMMENT='测试表'" in sql
    assert "f_get_curver_para_vn" in sql  # 生产库存储函数桩，保证 EXPLAIN 能过
    # 5.7 兼容：字段行不生成自增/DEFAULT，避免 mock 库与生产语义耦合
    column_lines = [line for line in sql.splitlines() if line.strip().startswith("`")]
    assert column_lines and not any("AUTO_INCREMENT" in line for line in column_lines)
    assert "COLLATE=" not in sql


def test_build_codes_payload_filters_effect_and_maps_case():
    """枚举字典：只留 SQL 用到的 code_type、take_effect_flag=1，且大小写映射到生产库写法。"""
    units = [{"statements": [{"sql": "left join m_p_code p on p.code_type='electypecode' and p.value=a.x"}]}]
    dumps = {
        "m_p_code.json": [
            {"code_type": "elecTypeCode", "value": "905", "name": "政策性交叉补贴", "take_effect_flag": 1},
            {"code_type": "elecTypeCode", "value": "999", "name": "已停用", "take_effect_flag": 0},
            {"code_type": "otherType", "value": "1", "name": "其它", "take_effect_flag": 1},
        ]
    }
    payload = M.build_codes_payload(units, dumps)
    assert payload["summary"]["usedCodeTypeCount"] == 1
    assert payload["summary"]["codeCount"] == 1
    assert payload["codes"] == [{"codeType": "elecTypeCode", "value": "905", "name": "政策性交叉补贴"}]
    assert payload["codeTypeMapping"] == {"electypecode": "elecTypeCode"}


def test_build_org_tree_payload():
    """组织树：按 id_path 排序，达州 5100150 能被单独找出（按单位统计的前提）。"""
    dumps = {
        "ac_org.json": [
            {"id": "5100150", "name": "达州供电公司", "short_name": "达州",
             "id_path": "510/51001/5100150/", "level": "1", "type": "0"},
            {"id": "510", "name": "省公司", "short_name": "", "id_path": "510/", "level": "0", "type": "0"},
        ]
    }
    payload = M.build_org_tree(dumps)
    assert payload["summary"]["nodeCount"] == 2
    assert payload["summary"]["dazhou"]["id"] == "5100150"
    assert payload["orgs"][0]["id"] == "510"
    assert set(payload["orgs"][0]) == {"id", "name", "id_path", "level", "type"}


def test_build_eval_draft_from_usable_statement():
    """评测题草案：从可用 SQL 反推问题/表/字段/难度，且只在表池内选题。"""
    units = [
        {
            "id": 1,
            "section": "用户欠费查询.sql",
            "question": "用户欠费查询",
            "domain": "电费",
            "sourceFile": "常用sql.sql",
            "reconstructed": False,
            "statements": [
                {
                    "index": 1,
                    "usable": True,
                    "sql": (
                        "select c.cons_no, m.rcvbl_amt from m_c_cons c "
                        "join m_a_rcvbl_flow m on c.cons_no=m.cons_no "
                        "where c.org_no like '5100150%' and m.rcvbl_ym='202601'"
                    ),
                    "tablesUsed": ["m_c_cons", "m_a_rcvbl_flow"],
                }
            ],
        }
    ]
    dumps = {"ac_org.json": [{"id": "5100150", "name": "达州供电公司", "short_name": "达州"}]}
    drafts, summary = M.build_eval_draft(units, {"m_c_cons", "m_a_rcvbl_flow"}, dumps)
    assert summary["questionCount"] == 1
    assert len(drafts) == 1
    draft = drafts[0]
    assert "达州" in draft["question"]
    assert draft["expectTables"] == ["m_c_cons", "m_a_rcvbl_flow"]
    assert draft["mustContain"] == ["rcvbl_amt", "rcvbl_ym"]
    assert draft["difficulty"] in ("EASY", "MEDIUM", "HARD")
    assert draft["id"] == 1


def test_build_eval_draft_skips_non_pool_and_non_business_units():
    """表池外语句、权限/流程类（其他域）单元不进入评测草案。"""
    units = [
        {
            "id": 1,
            "section": "外部表查询.sql",
            "question": "外部表查询",
            "domain": "电费",
            "sourceFile": "x.sql",
            "reconstructed": False,
            "statements": [{"index": 1, "usable": True, "sql": "select * from tmp_prc.xls_org",
                            "tablesUsed": ["tmp_prc.xls_org"]}],
        },
        {
            "id": 2,
            "section": "权限查询.sql",
            "question": "权限查询",
            "domain": "其他",
            "sourceFile": "x.sql",
            "reconstructed": False,
            "statements": [{"index": 1, "usable": True, "sql": "select * from ac_role",
                            "tablesUsed": ["ac_role"]}],
        },
    ]
    drafts, summary = M.build_eval_draft(units, {"m_c_cons"}, {"ac_org.json": []})
    assert drafts == []
    assert summary["questionCount"] == 0
