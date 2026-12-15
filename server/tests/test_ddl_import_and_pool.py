"""M19：单表 DDL 导入 + 范例同步表池 + 保存范例缺表提示。"""

from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.db import PlatformSession
from app.core.errors import BizError
from app.models import ChatMessage, ChatSession, ColumnDict, SqlExample, TableDict
from app.services.ddl_parser import first_sentence, parse_create_table
from app.services.schema_context import schema_context


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def _user_headers(client, operator="M19测试员"):
    response = client.post(
        "/api/auth/login", json={"password": "sqlgen@2026", "operatorName": operator}
    )
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


def _struct_engine():
    return create_engine(settings.db_struct_url, poolclass=NullPool)


def _drop_struct_table(name: str) -> None:
    engine = _struct_engine()
    try:
        with engine.begin() as conn:
            conn.execute(text(f"DROP TABLE IF EXISTS `{name}`"))
    finally:
        engine.dispose()


DDL = """-- M19 测试表
CREATE TABLE IF NOT EXISTS `m19_test_ddl` (
  `id` bigint(20) NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `cons_no` varchar(32) NOT NULL COMMENT '客户编号:国网营销规则',
  `amount` decimal(16,2) DEFAULT NULL COMMENT '金额（元）',
  `settle_flag` tinyint(4) DEFAULT NULL COMMENT '是否结算：（0否 1是）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_cons` (`cons_no`),
  KEY `idx_amount` (`amount`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='M19测试表：仅用于自动化测试';
"""


def test_ddl_parser_complex_and_errors():
    parsed = parse_create_table(DDL)
    assert parsed.table_name == "m19_test_ddl"
    assert parsed.table_comment.startswith("M19测试表")
    assert [column.name for column in parsed.columns] == ["id", "cons_no", "amount", "settle_flag"]
    assert parsed.columns[1].nullable is False
    assert parsed.columns[2].nullable is True
    assert parsed.columns[1].business_name == "客户编号"
    assert parsed.columns[2].business_name == "金额"
    assert "CREATE TABLE IF NOT EXISTS `m19_test_ddl`" in parsed.rebuilt_sql
    assert "PRIMARY KEY" in parsed.rebuilt_sql
    assert "UNIQUE KEY `uk_cons`" not in parsed.rebuilt_sql  # 约束行被跳过

    with_error = [
        "CREATE TABLE ()",
        "DROP TABLE x",
        "ALTER TABLE x ADD c int",
        "CREATE TABLE a (id int); DROP TABLE b;",
        "CREATE TABLE a (id int) ENGINE=InnoDB; CREATE TABLE b (id int);",
    ]
    for ddl in with_error:
        try:
            parse_create_table(ddl)
        except BizError as exc:
            assert str(exc)
        else:
            raise AssertionError(f"应当报错：{ddl}")


def test_ddl_preview_and_import(client):
    admin = _admin_headers(client)
    _drop_struct_table("m19_test_ddl")
    with PlatformSession() as db:
        db.execute(delete(ColumnDict).where(ColumnDict.ds_id == 2, ColumnDict.table_name == "m19_test_ddl"))
        db.execute(delete(TableDict).where(TableDict.ds_id == 2, TableDict.table_name == "m19_test_ddl"))
        db.commit()

    try:
        preview = client.post(
            "/api/admin/datasources/2/ddl/preview", headers=admin, json={"ddl": DDL}
        ).json()
        assert preview["code"] == 0, preview
        data = preview["data"]
        assert data["tableName"] == "m19_test_ddl"
        assert data["targetSchema"] == "epmp_mock"
        assert data["columnCount"] == 4
        assert data["existsInDict"] is False
        assert data["existsInStructDb"] is False
        assert data["columns"][1]["name"] == "cons_no"
        assert data["columns"][1]["type"] == "varchar(32)"
        assert data["columns"][1]["businessName"] == "客户编号"

        imported = client.post(
            "/api/admin/datasources/2/ddl/import", headers=admin, json={"ddl": DDL}
        ).json()
        assert imported["code"] == 0, imported
        result = imported["data"]
        assert result["tableName"] == "m19_test_ddl"
        assert result["created"] is True
        assert result["columnCount"] == 4
        assert result["poolStatus"] == 1
        assert result["dictTable"]["source"] == "MANUAL_DDL"

        engine = _struct_engine()
        try:
            with engine.connect() as connection:
                exists = connection.execute(
                    text(
                        "SELECT COUNT(*) FROM information_schema.tables "
                        "WHERE TABLE_SCHEMA='epmp_mock' AND TABLE_NAME='m19_test_ddl'"
                    )
                ).scalar_one()
        finally:
            engine.dispose()
        assert exists == 1

        with PlatformSession() as db:
            table = db.scalars(
                select(TableDict).where(
                    TableDict.ds_id == 2, TableDict.table_name == "m19_test_ddl"
                )
            ).first()
            assert table is not None
            assert table.pool_status == 1
            assert table.source == "MANUAL_DDL"
            assert table.business_name and table.business_name.startswith("M19测试表")
            columns = db.scalars(
                select(ColumnDict).where(
                    ColumnDict.ds_id == 2, ColumnDict.table_name == "m19_test_ddl"
                )
            ).all()
            assert {row.column_name for row in columns} == {
                "id", "cons_no", "amount", "settle_flag"
            }
            by_name = {row.column_name: row for row in columns}
            assert by_name["cons_no"].business_name == "客户编号"
            assert by_name["cons_no"].review_status == 1
            assert by_name["amount"].business_name == "金额"

        listed = client.get(
            "/api/admin/dict/tables?dsId=2&keyword=m19_test_ddl", headers=admin
        ).json()["data"]["list"]
        assert any(item["tableName"] == "m19_test_ddl" and item["poolStatus"] == 1 for item in listed)

        snapshot = schema_context.get_snapshot(2)
        table_schema = next(
            (item for item in snapshot.tables if item.table_name == "m19_test_ddl"), None
        )
        assert table_schema is not None and table_schema.pool_status == 1
    finally:
        _drop_struct_table("m19_test_ddl")
        with PlatformSession() as db:
            db.execute(delete(ColumnDict).where(ColumnDict.ds_id == 2, ColumnDict.table_name == "m19_test_ddl"))
            db.execute(delete(TableDict).where(TableDict.ds_id == 2, TableDict.table_name == "m19_test_ddl"))
            db.commit()
        schema_context.refresh(2)


def test_ddl_import_security(client):
    admin = _admin_headers(client)
    for ddl in ("DROP TABLE x", "ALTER TABLE x ADD c int", "CREATE TABLE a (id int); DROP TABLE b;"):
        body = client.post(
            "/api/admin/datasources/2/ddl/import", headers=admin, json={"ddl": ddl}
        ).json()
        assert body["code"] == 400, (ddl, body)

    # ds1 不是本地结构库
    demo = client.post(
        "/api/admin/datasources/1/ddl/import", headers=admin, json={"ddl": DDL}
    ).json()
    assert demo["code"] == 400
    assert "不是本地结构库" in demo["msg"]


def test_sync_table_pool_dry_run_and_apply(client):
    admin = _admin_headers(client)
    with PlatformSession() as db:
        rows = db.scalars(select(TableDict).where(TableDict.ds_id == 2)).all()
        backup = [(row.id, row.pool_status) for row in rows]
        before_map = {row.table_name.lower(): row.pool_status for row in rows}
    try:
        dry = client.post(
            "/api/admin/examples/sync-table-pool", headers=admin, json={"dsId": 2}
        ).json()
        assert dry["code"] == 0, dry
        data = dry["data"]
        assert data["applied"] is False
        assert "before" in data and data["before"]["pool"] == sum(1 for v in backup if v[1] == 1)
        with PlatformSession() as db:
            now = {
                row.table_name.lower(): row.pool_status
                for row in db.scalars(select(TableDict).where(TableDict.ds_id == 2)).all()
            }
        assert now == before_map, "dry-run 不允许改池状态"

        applied = client.post(
            "/api/admin/examples/sync-table-pool", headers=admin, json={"dsId": 2, "apply": True}
        ).json()
        assert applied["code"] == 0, applied
        result = applied["data"]
        assert result["applied"] is True
        assert "after" in result and "poolIn" in result and "missingTables" in result

        with PlatformSession() as db:
            known = {
                row.table_name.lower()
                for row in db.scalars(select(TableDict).where(TableDict.ds_id == 2)).all()
            }
            pool1 = {
                row.table_name.lower()
                for row in db.scalars(
                    select(TableDict).where(TableDict.ds_id == 2, TableDict.pool_status == 1)
                ).all()
            }
        expected = set(result["referenced"]) & known
        assert pool1 == expected
        assert result["after"]["pool"] == len(pool1)
    finally:
        with PlatformSession() as db:
            for table_id, pool_status in backup:
                row = db.get(TableDict, table_id)
                if row is not None:
                    row.pool_status = pool_status
            db.commit()
        schema_context.refresh(2)


def test_missing_tables_hints(client):
    admin = _admin_headers(client)
    # M29-B：案例 SQL 不允许 SELECT *，这里测缺表提示，用显式字段
    missing_sql = "SELECT id FROM no_such_table_xyz LIMIT 5"
    created_id = None
    imported_ids: list[int] = []
    session_id = None
    try:
        created = client.post(
            "/api/admin/examples",
            headers=admin,
            json={"dsId": 2, "question": "M19缺表测试", "sqlText": missing_sql},
        ).json()
        assert created["code"] == 0, created
        created_id = created["data"]["id"]
        assert "no_such_table_xyz" in created["data"]["missingTables"]

        imported = client.post(
            "/api/admin/examples/import",
            headers=admin,
            json={"dsId": 2, "sqlTexts": [missing_sql]},
        ).json()
        assert imported["code"] == 0, imported
        assert imported["data"]["items"] and "no_such_table_xyz" in imported["data"]["missingTables"]
        imported_ids = [item["id"] for item in imported["data"]["items"]]

        operator = "M19存范例员"
        with PlatformSession() as db:
            session = ChatSession(
                title="M19缺表", operator_name=operator, message_count=2, ds_id=2
            )
            db.add(session)
            db.flush()
            user_msg = ChatMessage(
                session_id=session.id, role="USER", operator_name=operator,
                question="M19缺表问题",
            )
            assistant = ChatMessage(
                session_id=session.id, role="ASSISTANT", operator_name=operator,
                question="M19缺表问题", sql_text=missing_sql, exec_status="OK",
            )
            db.add_all([user_msg, assistant])
            db.commit()
            session_id = session.id
        user = _user_headers(client, operator)
        saved = client.post(
            f"/api/chat/messages/{assistant.id}/save-example", headers=user, json={}
        ).json()
        assert saved["code"] == 0, saved
        assert "no_such_table_xyz" in saved["data"]["missingTables"]
    finally:
        with PlatformSession() as db:
            if created_id is not None:
                db.execute(delete(SqlExample).where(SqlExample.id == created_id))
            if imported_ids:
                db.execute(delete(SqlExample).where(SqlExample.id.in_(imported_ids)))
            db.execute(delete(SqlExample).where(SqlExample.question == "M19缺表问题"))
            if session_id is not None:
                db.execute(delete(ChatMessage).where(ChatMessage.session_id == session_id))
                db.execute(delete(ChatSession).where(ChatSession.id == session_id))
            db.commit()
