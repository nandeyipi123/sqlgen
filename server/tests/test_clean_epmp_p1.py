"""M33-P1 纯函数测试：O2 干扰表治理 / O3 字段中文名清洗（不连库、不写库）。"""

from app.tools import clean_epmp_column_names as o3
from app.tools import clean_epmp_noise as o2


# ----------------------------- O2 -----------------------------
def _o2_state():
    return {
        "tables": {
            "ac_resource": {"table_name": "ac_resource", "pool_status": 0, "business_name": "资源表"},
            "ac_role": {"table_name": "ac_role", "pool_status": 0, "business_name": "角色表"},
            "ac_role_resource": {"table_name": "ac_role_resource", "pool_status": 0, "business_name": "角色与资源关系表"},
            "ac_user": {"table_name": "ac_user", "pool_status": 1, "business_name": "用户表"},
        },
        "ac_tables": {},
        "ac_user_cols": {
            "password": {"column_name": "password", "is_deprecated": 0},
            "blood_type": {"column_name": "blood_type", "is_deprecated": 0},
            "user_name": {"column_name": "user_name", "is_deprecated": 0},
            "status_": {"column_name": "status_", "is_deprecated": 0},
        },
        "status_rows": [
            {
                "table_name": "ac_user",
                "column_name": "status_",
                "code_type": "statusCode",
                "code_type_source": "INFERRED",
                "is_enum": 0,
                "review_status": 1,
            }
        ],
        "pool2_tables": [],
        "untouched": {"t_sql_example": 71},
    }


def test_o2_plan_changes_and_idempotent():
    state = _o2_state()
    plan = o2._plan(state)
    assert {item["table"] for item in plan["promote"]} == {"ac_resource", "ac_role", "ac_role_resource"}
    assert plan["rename"]["old_name"] == "用户表"
    assert plan["rename"]["new_name"] == "系统操作员/收费员表"
    assert not any(word in plan["rename"]["new_name"] for word in ("用户", "客户", "用电"))
    assert [item["column"] for item in plan["deprecate"]] == ["password", "blood_type"]
    assert [(item["table"], item["column"]) for item in plan["status_clear"]] == [("ac_user", "status_")]

    # 应用目标状态后再次计算 → 无变更（幂等）
    after = _o2_state()
    for item in plan["promote"]:
        after["tables"][item["table"]]["pool_status"] = 2
    after["tables"]["ac_user"]["business_name"] = o2.AC_USER_NAME
    for column in ("password", "blood_type"):
        after["ac_user_cols"][column]["is_deprecated"] = 1
    after["status_rows"] = []
    assert o2._plan(after)["promote"] == []
    assert o2._plan(after)["rename"] is None
    assert o2._plan(after)["deprecate"] == []
    assert o2._plan(after)["status_clear"] == []


def test_o2_sql_scope_and_content():
    sql = o2.build_sql()
    assert "SET `pool_status` = 2" in sql
    assert "'ac_resource', 'ac_role', 'ac_role_resource'" in sql
    assert o2.AC_USER_NAME in sql
    assert "`is_deprecated` = 1" in sql
    assert "`code_type` = NULL, `code_type_source` = NULL" in sql
    assert "`ds_id` = 2" in sql
    assert "`ds_id` = 1" not in sql
    assert "DELETE" not in sql and "INSERT" not in sql and "DROP" not in sql
    # 不触碰案例/问答表
    for table in ("t_sql_example", "t_chat_session", "t_chat_message", "t_llm_call_log"):
        assert f"UPDATE `{table}`" not in sql
    assert all(column in o2.AC_USER_DEPRECATE for column in ("password", "blood_type", "recommended_role", "code"))


def test_o2_backup_restores_old_values():
    state = _o2_state()
    plan = o2._plan(state)
    backup = o2._backup_sql(state, plan, "20261215-000000")
    assert "UPDATE `t_table_dict` SET `pool_status` = 0" in backup
    assert "UPDATE `t_table_dict` SET `business_name` = '用户表'" in backup
    assert "UPDATE `t_column_dict` SET `is_deprecated` = 0" in backup
    assert "`code_type` = 'statusCode', `code_type_source` = 'INFERRED'" in backup
    assert "`ds_id` = 2" in backup and "`ds_id` = 1" not in backup


# ----------------------------- O3 -----------------------------
def _o3_rows():
    return [
        {"table_name": "t_demo", "column_name": "id", "business_name": "本实体记录唯一标识", "column_comment": "本实体记录唯一标识", "review_status": 1, "is_deprecated": 0},
        {"table_name": "t_demo", "column_name": "charge_id", "business_name": "本实体记录唯一标识", "column_comment": "本实体记录唯一标识", "review_status": 1, "is_deprecated": 0},
        {"table_name": "t_demo", "column_name": "note_id", "business_name": "本实体记录唯一标识", "column_comment": "本实体记录唯一标识", "review_status": 1, "is_deprecated": 0},
        {"table_name": "t_demo", "column_name": "create_time", "business_name": None, "column_comment": None, "review_status": 1, "is_deprecated": 0},
        {"table_name": "t_demo", "column_name": "create_user2", "business_name": "创建时间", "column_comment": "创建时间", "review_status": 1, "is_deprecated": 0},
        {"table_name": "t_demo", "column_name": "rcved_date", "business_name": "null", "column_comment": "null", "review_status": 1, "is_deprecated": 0},
        {"table_name": "t_demo", "column_name": "very_long", "business_name": "x" * 26, "column_comment": "", "review_status": 1, "is_deprecated": 0},
        {"table_name": "t_demo", "column_name": "normal", "business_name": "正常名称", "column_comment": "正常名称", "review_status": 1, "is_deprecated": 0},
        {"table_name": "m_p_syspara", "column_name": "org_no", "business_name": "参数值的单位", "column_comment": "参数值的单位", "review_status": 1, "is_deprecated": 0},
        {"table_name": "m_p_syspara", "column_name": "unit", "business_name": "参数值的单位", "column_comment": "参数值的单位", "review_status": 1, "is_deprecated": 0},
    ]


def test_o3_hit_rules_and_exclusions():
    rows = _o3_rows()
    hit = o3._find_hits(rows)
    # id 命中的是套话，不是同名（同名只统计非 id 字段）
    assert "套话正则" in hit[("t_demo", "id")]
    assert "表内同名" not in hit[("t_demo", "id")]
    # charge_id / note_id 与另一个非 id 字段同名
    assert "表内同名" in hit[("t_demo", "charge_id")]
    assert "表内同名" in hit[("t_demo", "note_id")]
    # 空 / 字符串 null / 过长
    assert "空或过长" in hit[("t_demo", "create_time")]
    assert "空或过长" in hit[("t_demo", "rcved_date")]
    assert "空或过长" in hit[("t_demo", "very_long")]
    # 正常字段、作为占位的未命中字段不进入
    assert ("t_demo", "normal") not in hit
    assert ("t_demo", "create_user2") not in hit
    # m_p_syspara.org_no 与 unit 同名；两者命中，但表字段规则会区分
    assert "表内同名" in hit[("m_p_syspara", "org_no")]
    assert "表内同名" in hit[("m_p_syspara", "unit")]


def test_o3_generated_names_short_unique_and_clean():
    rows = _o3_rows()
    hit = o3._find_hits(rows)
    gen, warnings = o3._generate_names(rows, hit, {})
    assert warnings == []
    for key, item in gen.items():
        name = item["name"]
        assert name and len(name) <= 15, (key, name)
        assert not o3.BOILERPLATE_RE.search(name), (key, name)
    by_table = {}
    for (table, _column), item in gen.items():
        by_table.setdefault(table, []).append(item["name"])
    for names in by_table.values():
        assert len(names) == len(set(names)), names
    # 与未清洗字段去重：create_time 因保留字段“创建时间”占用，自动加后缀
    assert gen[("t_demo", "create_time")]["name"] == "创建时间2"
    # 表字段规则优先
    assert gen[("m_p_syspara", "org_no")]["name"] == "参数所属单位编码"
    assert gen[("m_p_syspara", "unit")]["name"] == "参数值单位"
    assert gen[("t_demo", "rcved_date")]["name"] == "实收日期"
    # 模拟清洗后命中为 0
    sim = o3._simulate_counts(rows, gen)
    assert sim["hit_total"] == 0 and sim["boilerplate"] == 0 and sim["empty_or_long"] == 0 and sim["duplicate"] == 0


def test_o3_sql_and_backup_scope():
    rows = _o3_rows()
    hit = o3._find_hits(rows)
    gen, _ = o3._generate_names(rows, hit, {})
    for key, item in gen.items():
        row = next(r for r in rows if (r["table_name"], r["column_name"]) == key)
        item["original_review_status"] = row["review_status"]
    sql = o3.build_sql({(r["table_name"], r["column_name"]): r for r in rows}, gen)
    assert sql.count("UPDATE `t_column_dict`") == len(gen)
    assert "`ds_id` = 2" in sql and "`ds_id` = 1" not in sql
    assert "`review_status` = 3" in sql
    for table in ("t_table_dict", "t_sql_example", "t_chat_session", "t_chat_message"):
        assert f"UPDATE `{table}`" not in sql
    # 回滚保留原 review_status（含 0）
    gen[("t_demo", "create_time")]["original_review_status"] = 0
    backup = o3._backup_sql(gen, "20261215-000000")
    assert "`review_status` = 0" in backup
    assert "`ds_id` = 2" in backup and "`ds_id` = 1" not in backup
    assert "`business_name` = NULL" in backup  # create_time 原值为 None
