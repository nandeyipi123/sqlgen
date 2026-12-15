"""M33-P3：O7 JOIN 图谱接入（schema_context 集成）测试。"""

from app.core.config import settings
from app.services.schema_context import schema_context


def test_case_schema_appends_join_section_and_bridge():
    text = schema_context.build_schema_text(
        ds_id=2,
        question="查询计量点和电能表",
        table_columns={
            "m_c_mp": {"id", "cons_id", "tg_id", "line_id"},
            "m_c_meter": {"id"},
        },
        fallback_limit=0,
    )
    assert "## 表关联关系（JOIN 必须严格遵循，禁止臆造关联键）" in text
    assert "### m_c_meter_mp_rela" in text
    assert "m_c_mp.id = m_c_meter_mp_rela.mp_id" in text
    assert "m_c_meter.id = m_c_meter_mp_rela.meter_id" in text
    # 关系段附在 schema 末尾
    assert text.index("## 表关联关系") > text.rindex("### ")


def test_dual_key_join_rendered():
    text = schema_context.build_schema_text(
        ds_id=2,
        table_columns={
            "m_e_cons_prc_amt_arc": {"id", "para_vn", "prc_code"},
            "m_e_cat_prc": {"id", "para_vn", "prc_code"},
        },
        fallback_limit=0,
    )
    assert "## 表关联关系" in text
    section = text.split("## 表关联关系", 1)[1]
    assert "para_vn" in section and "prc_code" in section


def test_ds1_has_no_join_section():
    text = schema_context.build_schema_text(
        ds_id=1,
        table_columns={"c_khxx": {"khbh", "khmc"}},
        fallback_limit=0,
        question="查询客户档案",
    )
    assert "## 表关联关系" not in text
    assert "m_c_meter_mp_rela" not in text


def test_join_graph_switch_off(monkeypatch):
    monkeypatch.setattr(settings, "join_graph_enabled", False)
    text = schema_context.build_schema_text(
        ds_id=2,
        table_columns={
            "m_c_mp": {"id", "cons_id"},
            "m_c_meter": {"id"},
        },
        fallback_limit=0,
    )
    assert "## 表关联关系" not in text
    assert "### m_c_meter_mp_rela" not in text
