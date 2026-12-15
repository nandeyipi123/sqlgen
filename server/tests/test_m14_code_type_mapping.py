"""M14 测试：字段→code_type 落库、统一优先级、管理端编辑与两处同步。"""

import pytest
from sqlalchemy import and_, select

from app.core.db import PlatformSession
from app.models import ColumnDict, TableDict
from app.services.enum_mapping import resolve_column_codes
from app.services.schema_context import schema_context


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def _get_column(table: str, column: str) -> ColumnDict:
    with PlatformSession() as db:
        return db.scalars(
            select(ColumnDict).where(
                ColumnDict.ds_id == 2,
                ColumnDict.table_name == table,
                ColumnDict.column_name == column,
            )
        ).first()


def _snapshot_column(table: str, column: str):
    snapshot = schema_context.get_snapshot(2)
    for tbl in snapshot.tables:
        if tbl.table_name != table:
            continue
        for col in tbl.columns:
            if col.column_name == column:
                return col
    return None


def test_migration_0007_columns_and_index():
    from sqlalchemy import inspect

    from app.core.db import platform_engine

    inspector = inspect(platform_engine)
    columns = {item["name"] for item in inspector.get_columns("t_column_dict")}
    assert {"code_type", "code_type_source"} <= columns
    indexes = {item["name"] for item in inspector.get_indexes("t_column_dict")}
    assert "idx_code_type" in indexes


def test_priority_order_pure():
    code_dict = {
        "psvoltcode": {"01": "10kV", "02": "35kV"},
        "electypecode": {"905": "政策性交叉补贴"},
    }
    # 1) column 字段最优先（即使驼峰能命中别的类型）
    r1 = resolve_column_codes("elec_type_code", "psVoltCode", "SQL", code_dict, [])
    assert r1.code_type == "psVoltCode" and r1.value_source == "CODE_DICT"
    assert r1.resolved_by == "COLUMN_FIELD" and r1.code_type_source == "SQL"

    # 2) 驼峰兜底
    r2 = resolve_column_codes("elec_type_code", None, None, code_dict, [])
    assert r2.code_type == "elecTypeCode" and r2.resolved_by == "INFERRED"

    # 3) 字段采样枚举
    r3 = resolve_column_codes("gds", None, None, {}, [("YC", "城东")])
    assert r3.value_source == "COLUMN_ENUM" and r3.code_type is None
    assert r3.pairs == [("YC", "城东")]

    # 4) 都没有 → null + hint
    r4 = resolve_column_codes("cons_name", None, None, {}, [])
    assert r4.code_type is None and r4.pairs == [] and r4.hint

    # 5) 配了 code_type 但代码字典没有 → 保留类型 + hint，不瞎给值
    r5 = resolve_column_codes("volt_code", "psVoltCode", "MANUAL", {}, [])
    assert r5.code_type == "psVoltCode" and r5.pairs == [] and r5.hint


def test_generic_bare_names_not_camel_inferred():
    """M33-P1 O2：裸 status/status_/type/mode 等歧义列名不再做驼峰兜底。"""
    code_dict = {
        "statuscode": {"0": "正常用电客户", "9": "已销户客户"},
        "typecode": {"01": "类型一"},
        "modecode": {"01": "方式一"},
        "flagcode": {"01": "是"},
    }
    for column in ("status", "status_", "type", "type_", "category", "flag", "state", "code", "level", "kind", "mode"):
        resolved = resolve_column_codes(column, None, None, code_dict, [])
        assert resolved.code_type is None, column
        assert resolved.resolved_by is None, column
        assert resolved.value_source is None, column
        assert resolved.hint, column

    # 显式 code_type 仍然最优先（不受黑名单影响）
    explicit = resolve_column_codes("status_", "statusCode", "MANUAL", code_dict, [])
    assert explicit.code_type == "statusCode" and explicit.resolved_by == "COLUMN_FIELD"
    assert explicit.code_type_source == "MANUAL"

    # 有字段采样枚举时退回 COLUMN_ENUM
    fallback = resolve_column_codes("status_", None, None, code_dict, [("0", "正常"), ("1", "停用")])
    assert fallback.code_type is None
    assert fallback.value_source == "COLUMN_ENUM"
    assert fallback.resolved_by == "COLUMN_ENUM"
    assert fallback.pairs == [("0", "正常"), ("1", "停用")]

    # 带 _code 后缀的 status_code 不在黑名单里，仍可驼峰兜底
    inferred = resolve_column_codes("status_code", None, None, code_dict, [])
    assert inferred.code_type == "statusCode" and inferred.resolved_by == "INFERRED"


def test_admin_set_code_type_syncs_field_codes_and_schema(client):
    headers = _admin_headers(client)
    original = _get_column("m_c_cons", "volt_code")
    original_type, original_source = original.code_type, original.code_type_source
    try:
        # 管理端手工设置
        updated = client.put(
            f"/api/admin/dict/columns/{original.id}",
            headers=headers,
            json={"codeType": "psVoltCode"},
        ).json()
        assert updated["code"] == 0, updated
        data = updated["data"]
        assert data["codeType"] == "psVoltCode"
        assert data["codeTypeSource"] == "MANUAL"
        assert data["needsCodeTypeMapping"] is False

        # field-codes 立即生效
        field = client.get(
            "/api/admin/enums/field-codes?dsId=2&tableName=m_c_cons&columnName=volt_code",
            headers=headers,
        ).json()["data"]
        assert field["codeType"] == "psVoltCode"
        assert field["codeTypeSource"] == "MANUAL"
        assert field["resolvedBy"] == "COLUMN_FIELD"
        assert field["total"] == 13
        first_value, first_name = field["list"][0]["value"], field["list"][0]["name"]

        # schema_context 注入同步（update 内部已 refresh）
        snapshot_col = _snapshot_column("m_c_cons", "volt_code")
        assert snapshot_col is not None
        assert snapshot_col.code_type == "psVoltCode"
        assert len(snapshot_col.pairs) == 13
        schema_text = schema_context.build_schema_text(table_names=["m_c_cons"], ds_id=2)
        assert first_name in schema_text
        assert f"{first_value}={first_name}" in schema_text

        # 像数据迁移脚本那样直接 UPDATE → field-codes 实时可见；refresh 后 schema 也更新
        with PlatformSession() as db:
            row = db.get(ColumnDict, original.id)
            row.code_type = "custSortCode"
            row.code_type_source = "SQL"
            db.commit()
        field2 = client.get(
            "/api/admin/enums/field-codes?dsId=2&tableName=m_c_cons&columnName=volt_code",
            headers=headers,
        ).json()["data"]
        assert field2["codeType"] == "custSortCode"
        assert field2["total"] == 14
        refreshed = client.post("/api/admin/dict/refresh", headers=headers).json()
        assert refreshed["code"] == 0 and refreshed["data"]["refreshed"] is True
        assert _snapshot_column("m_c_cons", "volt_code").code_type == "custSortCode"

        # 清空映射：退回推断/无映射
        cleared = client.put(
            f"/api/admin/dict/columns/{original.id}",
            headers=headers,
            json={"codeType": ""},
        ).json()["data"]
        assert cleared["codeType"] is None
        field3 = client.get(
            "/api/admin/enums/field-codes?dsId=2&tableName=m_c_cons&columnName=volt_code",
            headers=headers,
        ).json()["data"]
        assert field3["codeType"] is None and field3["list"] == []
        assert cleared["needsCodeTypeMapping"] is True

        # 非法代码类型 → 400
        bad = client.put(
            f"/api/admin/dict/columns/{original.id}",
            headers=headers,
            json={"codeType": "NO_SUCH_CODE_TYPE"},
        ).json()
        assert bad["code"] == 400
    finally:
        with PlatformSession() as db:
            row = db.get(ColumnDict, original.id)
            row.code_type = original_type
            row.code_type_source = original_source
            db.commit()
        schema_context.refresh(2)


def _find_unmapped_enum_field() -> tuple[str, str] | None:
    """找一个「标了枚举 + 没有 code_type + 驼峰也推断不出 + 所属表在核心池」的字段。

    知识库在持续补映射（当前 141/173 已映射），所以不能写死 m_c_cons 的某个字段 ——
    映射补齐后那种写法会误报。返回 None 表示所有枚举字段都映射好了。
    """
    with PlatformSession() as db:
        rows = db.execute(
            select(ColumnDict.table_name, ColumnDict.column_name)
            .join(
                TableDict,
                and_(
                    TableDict.table_name == ColumnDict.table_name,
                    TableDict.ds_id == ColumnDict.ds_id,
                ),
            )
            .where(
                ColumnDict.ds_id == 2,
                ColumnDict.is_enum == 1,
                ColumnDict.code_type.is_(None),
                TableDict.pool_status == 1,
            )
            .order_by(ColumnDict.table_name, ColumnDict.column_name)
        ).all()
    for table_name, column_name in rows:
        column = _snapshot_column(table_name, column_name)
        if column is not None and column.code_type is None:
            return table_name, column_name
    return None


def test_unmapped_is_enum_visible_and_not_injected(client):
    found = _find_unmapped_enum_field()
    if found is None:
        pytest.skip("ds2 的枚举字段已全部映射到代码表，没有待映射字段")
    table_name, column_name = found

    headers = _admin_headers(client)
    body = client.get(
        f"/api/admin/dict/columns?dsId=2&tableName={table_name}&page=1&size=200",
        headers=headers,
    ).json()["data"]
    sample = next(item for item in body["list"] if item["columnName"] == column_name)
    # 管理端要能看见「标了枚举但映射不到代码表」的黄标数据
    assert sample["isEnum"] is True
    assert sample["needsCodeTypeMapping"] is True
    assert sample["codeTypeResolved"] is None
    assert sample["enumValueCount"] == 0
    assert sample["mappingHint"]

    snapshot_col = _snapshot_column(table_name, column_name)
    assert snapshot_col is not None and snapshot_col.pairs == []
    # 映射不到的字段不注入枚举（prompt 里不会出现臆造值）
    text = schema_context.build_schema_text(table_names=[table_name], ds_id=2)
    assert column_name in text
