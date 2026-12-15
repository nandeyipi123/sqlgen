"""M9 组织字典测试：迁移、按关键词召回、prompt 组织段、规则 14、guard warning、管理接口。"""

from sqlalchemy import delete, func, inspect, select

from app.core.db import PlatformSession, platform_engine
from app.models import Datasource, OrgDict
from app.services import sql_guard
from app.services.prompt_builder import build_generate_messages
from app.services.schema_context import schema_context


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def test_epmp_org_dict_cleaned():
    """ds2 组织字典清洗后（M5）：没有部门/变电站噪声、供电所保留、层级与上级连续。

    背景：旧字典是 ac_org 原样导入的 831 条，其中 500+ 条是部门/班组/变电站，
    会被召回并注入 prompt（"公司领导""市场营销部"被当成可过滤的单位）。
    清洗后只保留单位级（公司 + 供电所/服务站），编码仍取自生产 ac_org.id。
    """
    schema_context.refresh(2)
    with PlatformSession() as db:
        rows = db.scalars(select(OrgDict).where(OrgDict.ds_id == 2)).all()
    enabled = [row for row in rows if row.enabled == 1]
    assert len(enabled) >= 280, f"清洗后启用行过少：{len(enabled)}"

    names = {row.org_name for row in enabled}
    for bad in ("公司领导", "市场营销部", "综合管理部", "电力调度中心", "测试"):
        assert bad not in names, f"部门/测试噪声未清掉：{bad}"
    assert not any("变电站" in name for name in names)

    # 供电所级必须保留：真实 SQL 里出现过 org_no LIKE '510010233%'（北坝供电所 ×17 处）
    assert "北坝供电所" in names
    by_no = {row.org_no: row for row in rows}
    assert by_no["510010233"].parent_no == "5100102"
    assert by_no["510010233"].level == 3
    assert by_no["5100150"].level == 2

    # 上级存在且层级连续
    for row in enabled:
        if row.parent_no:
            assert row.parent_no in by_no, f"{row.org_no} 的上级不在字典里"
            assert by_no[row.parent_no].level == row.level - 1, f"{row.org_no} 层级不连续"

    # 爬取树里 ac_org 没有的节点以 enabled=0 导入，不参与 prompt 注入
    disabled = {row.org_no for row in rows if row.enabled == 0}
    snapshot = schema_context.get_snapshot(2)
    snapshot_nos = {org.org_no for org in snapshot.orgs}
    assert not (disabled & snapshot_nos), "禁用组织不应注入 prompt"


def test_org_recall_ignores_ambiguous_windows():
    """问「北坝供电所」不应把所有「XX坝供电所」都召回来（"坝供"是多个单位名的共性片段）。"""
    schema_context.refresh(2)
    text = schema_context.build_org_text("北坝供电所2025年欠费", ds_id=2)
    assert "510010233" in text
    assert "北坝供电所" in text
    assert "510011038" not in text, "牛牛坝供电所（另一家公司）不应被召回"


def _make_datasource(name_suffix: str) -> int:
    with PlatformSession() as db:
        row = Datasource(
            name="M9测试库_" + name_suffix,
            db_type="mysql",
            jdbc_url="mysql+pymysql://u:p@127.0.0.1:3306/epmp_mock",
            username="u",
            password_enc="p",
            db_schema="epmp_mock",
            display_name="M9测试库" + name_suffix,
            enabled=1,
            is_default=0,
        )
        db.add(row)
        db.commit()
        return row.id


def _add_orgs(ds_id: int) -> dict[str, int]:
    rows = [
        ("510", "达州电力集团有限公司", "达电集团", 1, None),
        ("51001", "达州供电公司", None, 2, "510"),
        ("5100150", "永安电力", "永安供电", 3, "51001"),
        ("5100160", "开江电力", None, 3, "51001"),
        ("520", "成都供电公司", None, 1, None),
    ]
    ids: dict[str, int] = {}
    with PlatformSession() as db:
        for org_no, org_name, short_name, level, parent_no in rows:
            row = OrgDict(
                ds_id=ds_id, org_no=org_no, org_name=org_name, short_name=short_name,
                level=level, parent_no=parent_no,
                id_path=f"{org_no}/", name_path=org_name,
            )
            db.add(row)
            db.flush()
            ids[org_no] = row.id
        db.commit()
    schema_context.refresh(ds_id)
    return ids


def _cleanup(ds_id: int) -> None:
    with PlatformSession() as db:
        db.execute(delete(OrgDict).where(OrgDict.ds_id == ds_id))
        db.execute(delete(Datasource).where(Datasource.id == ds_id))
        db.commit()
    schema_context.refresh()


def test_migration_0005_org_dict_table():
    inspector = inspect(platform_engine)
    assert "t_org_dict" in set(inspector.get_table_names())
    columns = {item["name"] for item in inspector.get_columns("t_org_dict")}
    assert {
        "ds_id", "org_no", "org_name", "short_name", "level",
        "parent_no", "id_path", "name_path", "enabled", "sync_at",
    } <= columns
    indexes = {item["name"] for item in inspector.get_indexes("t_org_dict")}
    assert "uk_ds_org" in indexes


def test_org_recall_matched_and_ancestors():
    ds_id = _make_datasource("召回")
    try:
        _add_orgs(ds_id)
        text = schema_context.build_org_text("2026年10月永安电力收费明细", ds_id=ds_id)
        assert "## 组织单位" in text
        assert "永安电力" in text and "5100150" in text
        # 上级链：达州供电公司（本级）、达州电力集团有限公司
        assert "达州供电公司" in text and "达州电力集团有限公司" in text
        # 不相关单位不注入
        assert "开江电力" not in text
        assert "成都供电公司" not in text
        # 表格格式
        assert "| 单位名称 | org_no | 层级 | 上级 |" in text
    finally:
        _cleanup(ds_id)


def test_org_recall_falls_back_to_core_units():
    ds_id = _make_datasource("兜底")
    try:
        _add_orgs(ds_id)
        text = schema_context.build_org_text("统计客户数量", ds_id=ds_id)
        # 没有命中具体单位时，只注入 level<=2 的核心单位
        assert "达州电力集团有限公司" in text and "达州供电公司" in text
        assert "成都供电公司" in text
        assert "永安电力" not in text and "开江电力" not in text
    finally:
        _cleanup(ds_id)


def test_org_section_not_injected_after_m15():
    """M15：组织字典不再进 prompt（用户按标准格式直接给组织编号）。

    `build_org_text()` 仍保留（管理端/测试用），但 prompt_builder 不再调用它。
    """
    from app.services.prompt_builder import build_generate_messages

    build = build_generate_messages(
        "请查询组织编号为5100150下所有用户的欠费清单，包括列：用户编号、用户名称、欠费金额",
        ds_id=2,
    )
    system_content = build.messages[0]["content"]
    assert "## 组织单位" not in system_content
    assert build.orgs_text == ""
    # 规则里要求用组织编号前缀过滤（O8 起 ds2 使用 GENERATE_DS_2，措辞可能与全局模板不同）
    assert "org_no" in system_content and ("前缀" in system_content or "LIKE" in system_content)
    # 全局模板仍保留 org_no 前缀要求
    from app.services.prompt_builder import load_template

    assert "org_no 前缀" in load_template("GENERATE")
    # 方法本身仍可用（管理端/测试）
    schema_context.refresh(2)
    assert schema_context.build_org_text("达州", ds_id=2)
    # 示例库没有组织数据，调用也不报错
    assert schema_context.build_org_text("城东", ds_id=1) == ""


def test_prompt_rule14_org_no_prefix():
    from app.services.prompt_builder import load_template

    content = load_template("GENERATE")
    assert "过滤单位一律用组织编号" in content
    assert "严禁用 CASE WHEN org_no" in content
    assert "{orgs}" not in content


def test_sql_guard_warns_org_name_like():
    result = sql_guard.check(
        "SELECT id FROM ac_org WHERE ac_org.name LIKE '%永安%'", whitelist={}
    )
    assert result.ok is True
    assert any("组织单位" in warning for warning in result.warnings)

    result2 = sql_guard.check(
        "SELECT cons_no FROM m_c_cons WHERE cons_name LIKE '%永安%'", whitelist={}
    )
    assert result2.ok is True
    assert any("组织单位" in warning for warning in result2.warnings)


def test_admin_orgs_endpoint(client):
    ds_id = _make_datasource("接口")
    try:
        ids = _add_orgs(ds_id)
        headers = _admin_headers(client)
        listing = client.get(
            f"/api/admin/orgs?dsId={ds_id}&keyword=永安&page=1&size=10", headers=headers
        ).json()
        assert listing["code"] == 0, listing
        data = listing["data"]
        assert data["total"] == 1
        assert data["list"][0]["orgNo"] == "5100150"
        assert data["list"][0]["level"] == 3

        updated = client.put(
            f"/api/admin/orgs/{ids['5100150']}",
            headers=headers,
            json={"orgName": "永安供电公司", "enabled": True},
        ).json()
        assert updated["code"] == 0, updated
        assert updated["data"]["orgName"] == "永安供电公司"
    finally:
        _cleanup(ds_id)
