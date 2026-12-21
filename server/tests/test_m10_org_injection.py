"""M10 回归测试：schema 预算/短名注入、规则 14 禁 CASE 硬编码、guard 硬编码 warning、SCHEMA_OK 形状。"""

import json

from sqlalchemy import delete, select

from app.core.db import PlatformSession
from app.models import ColumnDict, Datasource, TableDict
from app.services import orchestrator, sql_guard
from app.services.exec_verifier import ExecResult
from app.services.llm_client import LlmResult
from app.services.prompt_builder import build_generate_messages, load_template
from app.services.schema_context import (
    LARGE_SCHEMA_TOKENS,
    MAX_SCHEMA_TOKENS,
    schema_context,
    schema_token_budget,
)


def _make_datasource() -> int:
    with PlatformSession() as db:
        row = Datasource(
            name="M10测试库",
            db_type="mysql",
            jdbc_url="mysql+pymysql://u:p@127.0.0.1:3306/demo_marketing",
            username="u",
            password_enc="p",
            db_schema="demo_marketing",
            display_name="M10测试库",
            enabled=1,
            is_default=0,
        )
        db.add(row)
        db.commit()
        return row.id


def _cleanup(ds_id: int) -> None:
    with PlatformSession() as db:
        db.execute(delete(ColumnDict).where(ColumnDict.ds_id == ds_id))
        db.execute(delete(TableDict).where(TableDict.ds_id == ds_id))
        db.execute(delete(Datasource).where(Datasource.id == ds_id))
        db.commit()
    schema_context.refresh()


def test_schema_token_budget_large_db():
    """大库（核心表 > 40）预算 16000；小库 12000。"""
    assert schema_token_budget(40) == MAX_SCHEMA_TOKENS == 12000
    assert schema_token_budget(41) == LARGE_SCHEMA_TOKENS == 16000
    assert schema_token_budget(84) == 16000


def test_schema_injects_short_name_not_long_comment():
    """schema 文本只注入 business_name 短名，不注入 column_comment 长文。"""
    ds_id = _make_datasource()
    long_comment = "1) 本字段用于记录客户编号，规则见国网营销管理代码集 5110.1；2) 第二个说明；3) 第三个说明，占用大量 token"
    try:
        with PlatformSession() as db:
            db.add(
                TableDict(
                    ds_id=ds_id, table_name="t_m10_demo", business_name="M10演示表",
                    pool_status=1,
                )
            )
            db.add(
                ColumnDict(
                    ds_id=ds_id, table_name="t_m10_demo", column_name="cons_no",
                    business_name="客户编号", column_comment=long_comment, review_status=1,
                )
            )
            db.commit()
        schema_context.refresh(ds_id)

        text = schema_context.build_schema_text(ds_id=ds_id)
        assert "M10演示表" in text and "客户编号" in text
        assert "1) 本字段用于记录客户编号" not in text
        assert long_comment not in text
    finally:
        _cleanup(ds_id)


def test_schema_dedupes_repeated_enums():
    """同一个枚举列表在多个字段重复出现时只展开一次（省 token，不丢信息）。"""
    ds_id = _make_datasource()
    try:
        with PlatformSession() as db:
            db.add(
                TableDict(
                    ds_id=ds_id, table_name="t_m10_enum", business_name="枚举表",
                    pool_status=1,
                )
            )
            for index, column_name in enumerate(("type_code", "sub_type_code"), start=1):
                db.add(
                    ColumnDict(
                        ds_id=ds_id, table_name="t_m10_enum", column_name=column_name,
                        business_name=f"类型{index}", review_status=1,
                    )
                )
                # 两条字段共享同一组枚举（模拟真实库 elecTypeCode 被多字段引用）
                from app.models import ColumnEnum

                for value, label in (("905", "政策性交叉补贴"), ("445", "污水处理")):
                    db.add(
                        ColumnEnum(
                            ds_id=ds_id, table_name="t_m10_enum", column_name=column_name,
                            enum_value=value, enum_label=label, review_status=1,
                        )
                    )
            db.commit()
        schema_context.refresh(ds_id)

        text = schema_context.build_schema_text(ds_id=ds_id)
        assert text.count("政策性交叉补贴") == 1
        assert "枚举同上" in text
    finally:
        from app.models import ColumnEnum

        with PlatformSession() as db:
            db.execute(delete(ColumnEnum).where(ColumnEnum.ds_id == ds_id))
            db.commit()
        _cleanup(ds_id)


def test_rule14_forbids_case_hardcoding():
    """M15 后规则 14 改为「用组织编号前缀 + 展示名称 JOIN ac_org + 禁止 CASE 硬编码」。"""
    content = load_template("GENERATE")
    assert "过滤单位一律用组织编号" in content
    assert "LEFT JOIN ac_org" in content
    assert "严禁用 CASE WHEN org_no THEN '单位名' 硬编码" in content


def test_org_section_removed_from_prompt():
    """M15：prompt 里不再有组织段（组织编号由用户提问直接给），但规则仍要求 JOIN ac_org 展示名称。"""
    build = build_generate_messages(
        "请查询组织编号为5100150下所有用户的欠费清单，包括列：用户编号、欠费金额", ds_id=2
    )
    system_content = build.messages[0]["content"]
    assert build.orgs_text == ""
    assert "## 组织单位" not in system_content
    assert "LEFT JOIN ac_org" in system_content


def test_sql_guard_warns_case_when_hardcode():
    sql = (
        "SELECT CASE a.org_no "
        "WHEN '5100102' THEN '三台永安电力股份有限公司' "
        "WHEN '510010217' THEN '潼川供电所' "
        "WHEN '510010218' THEN 'XX供电所' "
        "WHEN '510010219' THEN 'YY供电所' "
        "WHEN '510010220' THEN 'ZZ供电所' END AS 供电单位 "
        "FROM m_e_cons_snap_arc a"
    )
    result = sql_guard.check(sql, whitelist={})
    assert result.ok is True
    assert any("硬编码" in warning for warning in result.warnings)

    # JOIN ac_org 的正常写法不应触发硬编码 warning
    normal = (
        "SELECT o.name AS 供电单位 FROM m_e_cons_snap_arc a "
        "LEFT JOIN ac_org o ON a.org_no = o.id"
    )
    normal_result = sql_guard.check(normal, whitelist={})
    assert not any("硬编码" in warning for warning in normal_result.warnings)


def test_guard_no_warning_for_enum_case_translation():
    """规则 11 要求的枚举中文化（elec_type_code）不能被硬编码 warning 误伤。"""
    sql = (
        "SELECT CASE a.elec_type_code "
        "WHEN '100' THEN '大工业用电' WHEN '200' THEN '居民生活用电' "
        "WHEN '300' THEN '农业用电' WHEN '400' THEN '工商业用电' "
        "WHEN '905' THEN '政策性交叉补贴' END AS 用电类别 "
        "FROM m_c_cons a"
    )
    result = sql_guard.check(sql, whitelist={})
    assert not any("硬编码" in warning for warning in result.warnings)


def _fake_schema_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
    return LlmResult(
        content=json.dumps({"sql": "SELECT khbh, khmc FROM c_khxx LIMIT 5"}, ensure_ascii=False),
        prompt_tokens=10, completion_tokens=5, elapsed_ms=1, ok=True, model="fake",
    )


def test_schema_ok_result_shape(monkeypatch):
    """SCHEMA_OK 的 result.message 形状：rowCount=null / rows=[] / columns=[] / execError=null。"""
    monkeypatch.setattr(orchestrator.llm_client, "chat", _fake_schema_chat)
    monkeypatch.setattr(
        orchestrator, "explain", lambda sql, ds_id=None: ExecResult(ok=True, elapsed_ms=1)
    )
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "SCHEMA")

    message = None
    for event in orchestrator.run(None, "查询客户", "SCHEMA形状测试", persist=False, ds_id=1):
        if event.event == "result":
            message = event.data["message"]

    assert message is not None
    assert message["execStatus"] == "SCHEMA_OK"
    assert message["rowCount"] is None
    assert message["rowCountCapped"] is False
    assert message["rows"] == []
    assert message["columns"] == []
    assert message["execError"] is None
    assert message["knowledgeBaseId"] == 1


def test_schema_error_keeps_exec_error(monkeypatch):
    """EXPLAIN 失败时：execStatus=ERROR，execError 有值，仍然不返回数据/行数。"""
    monkeypatch.setattr(orchestrator.llm_client, "chat", _fake_schema_chat)
    monkeypatch.setattr(
        orchestrator,
        "explain",
        lambda sql, ds_id=None: ExecResult(
            ok=False, error="Unknown column 'bad_col' in 'field list'"
        ),
    )
    monkeypatch.setattr(orchestrator, "_exec_mode", lambda ds_id=None: "SCHEMA")
    monkeypatch.setattr(orchestrator, "MAX_EXEC_REPAIRS", 0)

    message = None
    for event in orchestrator.run(None, "查询客户", "SCHEMA失败形状", persist=False, ds_id=1):
        if event.event == "result":
            message = event.data["message"]

    assert message is not None
    assert message["execStatus"] == "ERROR"
    assert "bad_col" in (message["execError"] or "")
    assert message["rowCount"] is None
    assert message["rows"] == []
    assert message["columns"] == []

