"""M11 契约修正测试：columns 支持 dsId、org shortName 语义、枚举批量 skipped、库级试跑档位。"""

from sqlalchemy import delete, func, inspect, select

from app.core.db import PlatformSession, platform_engine
from app.models import (
    AppConfig,
    ColumnDict,
    ColumnEnum,
    Datasource,
    OrgDict,
    TableDict,
)
from app.services import orchestrator
from app.services.datasource_service import update_datasource


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def _user_headers(client):
    response = client.post(
        "/api/auth/login", json={"password": "sqlgen@2026", "operatorName": "M11测试员"}
    )
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


def _make_datasource(name_suffix: str) -> int:
    with PlatformSession() as db:
        row = Datasource(
            name="M11测试库_" + name_suffix,
            db_type="mysql",
            jdbc_url="mysql+pymysql://u:p@127.0.0.1:3306/demo_marketing",
            username="u",
            password_enc="p",
            db_schema="demo_marketing",
            display_name="M11测试库" + name_suffix,
            enabled=1,
            is_default=0,
        )
        db.add(row)
        db.commit()
        return row.id


def _cleanup(ds_id: int) -> None:
    with PlatformSession() as db:
        db.execute(delete(ColumnEnum).where(ColumnEnum.ds_id == ds_id))
        db.execute(delete(ColumnDict).where(ColumnDict.ds_id == ds_id))
        db.execute(delete(TableDict).where(TableDict.ds_id == ds_id))
        db.execute(delete(OrgDict).where(OrgDict.ds_id == ds_id))
        db.execute(delete(Datasource).where(Datasource.id == ds_id))
        db.commit()


def test_migration_0006_datasource_exec_mode():
    inspector = inspect(platform_engine)
    columns = {item["name"] for item in inspector.get_columns("t_datasource")}
    assert "exec_verify_mode" in columns


def test_dict_columns_accepts_ds_id(client):
    """GET /admin/dict/columns 支持 dsId；不传时默认库（不跨库串数据）。"""
    headers = _admin_headers(client)
    # 默认（不传 dsId）→ 默认知识库 ds_id=1
    default_body = client.get(
        "/api/admin/dict/columns?tableName=c_bdzz&page=1&size=50", headers=headers
    ).json()
    assert default_body["code"] == 0, default_body
    default_items = default_body["data"]["list"]
    assert default_items and all(item["dsId"] == 1 for item in default_items)

    # 显式 dsId=2 → epmp 字段（表名不同，能查到数据即可）
    epmp_body = client.get(
        "/api/admin/dict/columns?dsId=2&page=1&size=5", headers=headers
    ).json()
    assert epmp_body["code"] == 0, epmp_body
    epmp_items = epmp_body["data"]["list"]
    assert epmp_items and all(item["dsId"] == 2 for item in epmp_items)


def test_org_short_name_null_vs_empty(client):
    """shortName: null/不传 = 不更新；"" = 清空。"""
    ds_id = _make_datasource("ORG")
    try:
        with PlatformSession() as db:
            org = OrgDict(
                ds_id=ds_id, org_no="TEST001", org_name="测试单位",
                short_name="测试简称", level=1,
            )
            db.add(org)
            db.commit()
            org_id = org.id
        headers = _admin_headers(client)

        # null：不更新
        body = client.put(
            f"/api/admin/orgs/{org_id}", headers=headers, json={"shortName": None}
        ).json()
        assert body["code"] == 0, body
        assert body["data"]["shortName"] == "测试简称"

        # 空串：清空
        body = client.put(
            f"/api/admin/orgs/{org_id}", headers=headers, json={"shortName": ""}
        ).json()
        assert body["code"] == 0, body
        assert body["data"]["shortName"] is None
    finally:
        _cleanup(ds_id)


def test_enum_batch_review_returns_skipped(client):
    """GET/POST /admin/enums/batch-review 返回 {updated, skipped}。"""
    ds_id = _make_datasource("ENUM")
    try:
        with PlatformSession() as db:
            db.add(TableDict(
                ds_id=ds_id, table_name="t_enum_demo", business_name="枚举演示表", pool_status=1
            ))
            db.add(ColumnDict(
                ds_id=ds_id, table_name="t_enum_demo", column_name="type_code",
                business_name="类型", review_status=1,
            ))
            enum = ColumnEnum(
                ds_id=ds_id, table_name="t_enum_demo", column_name="type_code",
                enum_value="1", enum_label="类型一", review_status=0,
            )
            db.add(enum)
            db.commit()
            enum_id = enum.id

        headers = _admin_headers(client)
        body = client.post(
            "/api/admin/enums/batch-review",
            headers=headers,
            json={"ids": [enum_id, 999999999], "reviewStatus": 1},
        ).json()
        assert body["code"] == 0, body
        assert body["data"]["updated"] == 1
        assert body["data"]["skipped"] == 1
    finally:
        _cleanup(ds_id)


def test_per_datasource_exec_mode(client):
    """库级试跑档位优先于全局；API 可读写、可传空继承全局。"""
    ds_id = _make_datasource("MODE")
    try:
        global_mode = None
        with PlatformSession() as db:
            row = db.get(AppConfig, "exec_verify_mode")
            global_mode = (row.config_value or "AUTO").upper()
        # 未设置库级 → 继承全局
        assert orchestrator._exec_mode(ds_id) == global_mode

        headers = _admin_headers(client)
        updated = client.put(
            f"/api/admin/datasources/{ds_id}",
            headers=headers,
            json={"execVerifyMode": "SCHEMA"},
        ).json()
        assert updated["code"] == 0, updated
        assert updated["data"]["execVerifyMode"] == "SCHEMA"
        assert updated["data"]["effectiveExecVerifyMode"] == "SCHEMA"
        assert orchestrator._exec_mode(ds_id) == "SCHEMA"
        assert orchestrator._exec_mode(1) == global_mode  # 其它库不受影响

        # 知识库列表带库级/生效档位
        kb = client.get("/api/knowledge-bases", headers=_user_headers(client)).json()["data"]
        item = next(entry for entry in kb if entry["id"] == ds_id)
        assert item["execVerifyMode"] == "SCHEMA"
        assert item["effectiveExecVerifyMode"] == "SCHEMA"

        # 空串 → 继承全局
        cleared = client.put(
            f"/api/admin/datasources/{ds_id}",
            headers=headers,
            json={"execVerifyMode": ""},
        ).json()
        assert cleared["code"] == 0, cleared
        assert cleared["data"]["execVerifyMode"] is None
        assert cleared["data"]["effectiveExecVerifyMode"] == global_mode
        assert orchestrator._exec_mode(ds_id) == global_mode

        # 非法档位 → 400
        bad = client.put(
            f"/api/admin/datasources/{ds_id}",
            headers=headers,
            json={"execVerifyMode": "XXX"},
        ).json()
        assert bad["code"] == 400
    finally:
        _cleanup(ds_id)
