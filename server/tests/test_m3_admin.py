"""M3 管理端接口测试：鉴权、配置、字典、枚举、口径、范例、数据源、同步、AI（mock）。"""

import json
import re

import pytest
from sqlalchemy import delete, func, select

from app.core.db import PlatformSession
from app.models import ChatMessage, ChatSession, ColumnDict, ColumnEnum, SqlExample, TableDict
from app.services.llm_client import LlmResult
from app.services.schema_context import schema_context

PROMPT_CODES = {"GENERATE", "REPAIR", "COLUMN_NAMING", "ENUM_LABELING", "EXAMPLE_DESCRIBE"}


# ---------- 夹具 ----------
@pytest.fixture()
def admin_headers(client):
    """管理员 token。"""
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


@pytest.fixture()
def user_headers(client):
    """普通用户 token。"""
    response = client.post(
        "/api/auth/login",
        json={"password": "sqlgen@2026", "operatorName": "M3测试员"},
    )
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


@pytest.fixture()
def restore_c_bdzz():
    """测试会改 c_bdzz 的待审字段，结束后恢复原状（M3 演示还要用）。"""
    with PlatformSession() as db:
        rows = db.scalars(select(ColumnDict).where(ColumnDict.table_name == "c_bdzz")).all()
        snapshot = [
            (row.id, row.review_status, row.business_name, row.ai_suggest, row.is_enum)
            for row in rows
        ]
    yield
    with PlatformSession() as db:
        for column_id, review_status, business_name, ai_suggest, is_enum in snapshot:
            row = db.get(ColumnDict, column_id)
            if row is not None:
                row.review_status = review_status
                row.business_name = business_name
                row.ai_suggest = ai_suggest
                row.is_enum = is_enum
        db.commit()
    schema_context.refresh()


@pytest.fixture()
def restore_c_tq_gds():
    """测试会改 c_tq.gds 的枚举含义，结束后恢复。"""
    with PlatformSession() as db:
        rows = db.scalars(
            select(ColumnEnum).where(
                ColumnEnum.table_name == "c_tq", ColumnEnum.column_name == "gds"
            )
        ).all()
        snapshot = [
            (row.id, row.enum_label, row.label_source, row.review_status, row.row_count)
            for row in rows
        ]
    yield
    with PlatformSession() as db:
        for enum_id, enum_label, label_source, review_status, row_count in snapshot:
            row = db.get(ColumnEnum, enum_id)
            if row is not None:
                row.enum_label = enum_label
                row.label_source = label_source
                row.review_status = review_status
                row.row_count = row_count
        db.commit()


# ---------- 鉴权 ----------
def test_admin_requires_admin_token(client, user_headers):
    """管理端接口：无 token 401，普通 token 403。"""
    assert client.get("/api/admin/config").status_code == 401
    assert client.get("/api/admin/config", headers=user_headers).status_code == 403


# ---------- 配置 ----------
def test_config_get_and_update(client, admin_headers):
    original = client.get("/api/admin/config", headers=admin_headers).json()["data"]
    try:
        assert original["llmConfigured"] is True
        assert original["execVerifyMode"] in ("AUTO", "SCHEMA", "MANUAL", "OFF")

        updated = client.put(
            "/api/admin/config", headers=admin_headers, json={"execVerifyMode": "MANUAL"}
        ).json()
        assert updated["code"] == 0
        assert updated["data"]["execVerifyMode"] == "MANUAL"

        invalid = client.put(
            "/api/admin/config", headers=admin_headers, json={"execVerifyMode": "BAD"}
        ).json()
        assert invalid["code"] == 400
    finally:
        client.put(
            "/api/admin/config",
            headers=admin_headers,
            json={"execVerifyMode": original["execVerifyMode"]},
        )


# ---------- 提示词 ----------
def test_prompts_list_and_update(client, admin_headers):
    items = client.get("/api/admin/prompts", headers=admin_headers).json()["data"]
    codes = {item["code"] for item in items}
    # 全局 5 段必须在；O8 起允许库级模板 GENERATE_DS_<id> / REPAIR_DS_<id>（如 GENERATE_DS_2）出现
    assert PROMPT_CODES <= codes
    assert all(
        code in PROMPT_CODES or re.match(r"^(GENERATE|REPAIR)_DS_\d+$", code) for code in codes
    ), f"出现了未放行的提示词 code：{codes - PROMPT_CODES}"

    generate = next(item for item in items if item["code"] == "GENERATE")
    same = client.put(
        "/api/admin/prompts/GENERATE",
        headers=admin_headers,
        json={"content": generate["content"]},
    ).json()
    assert same["code"] == 0

    invalid = client.put(
        "/api/admin/prompts/NOT_EXIST", headers=admin_headers, json={"content": "x"}
    ).json()
    assert invalid["code"] == 400


# ---------- 统计 / 日志 ----------
def test_stats_matches_database(client, admin_headers):
    # M12：不传 dsId = 默认知识库（ds_id=1）；也验证 ?dsId=2
    for ds_id in (1, 2):
        stats = client.get(
            f"/api/admin/stats?dsId={ds_id}", headers=admin_headers
        ).json()["data"]
        expected_keys = {
            "dsId",
            "todayCalls",
            "todayTokens",
            "todayCost",
            "budget",
            "budgetUsedPct",
            "reviewedColumns",
            "totalColumns",
            "pendingColumns",
            "glossaryCount",
            "exampleCount",
            "poolTableCount",
            "avgElapsedMs",
            "successRate",
        }
        assert expected_keys <= set(stats)
        assert stats["dsId"] == ds_id

        with PlatformSession() as db:
            total_columns = int(
                db.execute(
                    select(func.count(ColumnDict.id)).where(ColumnDict.ds_id == ds_id)
                ).scalar_one()
            )
            reviewed = int(
                db.execute(
                    select(func.count(ColumnDict.id)).where(
                        ColumnDict.ds_id == ds_id, ColumnDict.review_status.in_((1, 3))
                    )
                ).scalar_one()
            )
            pending = int(
                db.execute(
                    select(func.count(ColumnDict.id)).where(
                        ColumnDict.ds_id == ds_id, ColumnDict.review_status == 0
                    )
                ).scalar_one()
            )
            pool = int(
                db.execute(
                    select(func.count()).select_from(TableDict).where(
                        TableDict.ds_id == ds_id, TableDict.pool_status == 1
                    )
                ).scalar_one()
            )
        assert stats["totalColumns"] == total_columns
        assert stats["reviewedColumns"] == reviewed
        assert stats["pendingColumns"] == pending
        assert stats["poolTableCount"] == pool


def test_logs_endpoints(client, admin_headers):
    for path in ("/api/admin/logs/llm?page=1&size=5", "/api/admin/logs/chat?page=1&size=5"):
        body = client.get(path, headers=admin_headers).json()
        assert body["code"] == 0
        assert {"list", "total", "page", "size"} <= set(body["data"])


# ---------- 前台字典 ----------
def test_public_dict(client, user_headers):
    tables = client.get("/api/dict/tables", headers=user_headers).json()["data"]["list"]
    assert len(tables) >= 9
    assert any(item["tableName"] == "c_khxx" for item in tables)

    detail = client.get(
        "/api/dict/tables/c_khxx/columns", headers=user_headers
    ).json()["data"]
    assert len(detail["columns"]) >= 9
    gds = next(column for column in detail["columns"] if column["columnName"] == "gds")
    assert gds["isEnum"] is True
    assert "YC=" in (gds["enumPreview"] or "")

    search = client.get(
        "/api/dict/columns?keyword=客户&limit=5", headers=user_headers
    ).json()["data"]["list"]
    assert search
    assert "tableName" in search[0]


# ---------- 口径字典 CRUD ----------
def test_glossary_crud(client, admin_headers):
    created = client.post(
        "/api/admin/glossary",
        headers=admin_headers,
        json={
            "term": "测试术语M3",
            "synonyms": "测试,试测",
            "definition": "测试定义",
            "sqlHint": "1 = 1",
            "relatedTables": "c_khxx",
            "enabled": True,
        },
    ).json()
    assert created["code"] == 0
    glossary_id = created["data"]["id"]
    try:
        listed = client.get(
            "/api/admin/glossary?keyword=测试术语M3", headers=admin_headers
        ).json()["data"]
        assert listed["total"] == 1

        updated = client.put(
            f"/api/admin/glossary/{glossary_id}",
            headers=admin_headers,
            json={"definition": "新定义"},
        ).json()
        assert updated["data"]["definition"] == "新定义"
    finally:
        deleted = client.delete(
            f"/api/admin/glossary/{glossary_id}", headers=admin_headers
        ).json()
        assert deleted["code"] == 0


# ---------- 范例导入 + AI 描述（mock） ----------
def test_example_import_and_ai_describe(client, admin_headers, monkeypatch):
    sql_texts = [
        "SELECT khbh, khmc FROM c_khxx LIMIT 5",
        "SELECT SUM(ysje) AS 应收 FROM c_ysdf WHERE ym = '202610'",
    ]
    imported = client.post(
        "/api/admin/examples/import",
        headers=admin_headers,
        json={"sqlTexts": sql_texts},
    ).json()["data"]["items"]
    ids = [item["id"] for item in imported]
    assert len(ids) == 2

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        return LlmResult(
            content=json.dumps({"question": "测试问题描述", "domain": "电费"}, ensure_ascii=False),
            prompt_tokens=10,
            completion_tokens=5,
            elapsed_ms=1,
            ok=True,
            model="fake",
        )

    monkeypatch.setattr("app.services.example_admin.llm_client.chat", fake_chat)
    try:
        described = client.post(
            "/api/admin/examples/ai-describe",
            headers=admin_headers,
            json={"ids": ids},
        ).json()["data"]
        assert described["updated"] == 2

        listing = client.get(
            "/api/admin/examples?page=1&size=100", headers=admin_headers
        ).json()["data"]["list"]
        rows = {item["id"]: item for item in listing if item["id"] in ids}
        assert rows[ids[0]]["question"] == "测试问题描述"
        assert rows[ids[0]]["domain"] == "电费"
    finally:
        for example_id in ids:
            client.delete(f"/api/admin/examples/{example_id}", headers=admin_headers)


# ---------- 数据源 CRUD / 测试连接 ----------
def test_datasource_crud_and_connection_test(client, admin_headers):
    payload = {
        "name": "测试数据源M3",
        "jdbcUrl": "mysql+pymysql://sqlgen_ro:***@127.0.0.1:3306/demo_marketing",
        "username": "sqlgen_ro",
        "password": "sqlgen_ro_2026",
        "dbSchema": "demo_marketing",
    }
    created = client.post("/api/admin/datasources", headers=admin_headers, json=payload).json()
    assert created["code"] == 0, created
    ds_id = created["data"]["id"]
    try:
        listing = client.get("/api/admin/datasources", headers=admin_headers).json()["data"]["list"]
        item = next(row for row in listing if row["id"] == ds_id)
        # 密码必须脱敏（字段和连接串里都不能出现明文）
        assert item["password"] == "****"
        assert "sqlgen_ro_2026" not in item["jdbcUrl"]

        tested = client.post(
            f"/api/admin/datasources/{ds_id}/test", headers=admin_headers
        ).json()["data"]
        assert tested["ok"] is True
        assert tested["readOnly"] is True
        assert tested["version"]
    finally:
        client.delete(f"/api/admin/datasources/{ds_id}", headers=admin_headers)


# ---------- 字典同步（必须保留人工数据） ----------
def test_dict_sync_preserves_manual_data(client, admin_headers):
    with PlatformSession() as db:
        before_tables = int(db.execute(select(func.count(TableDict.id))).scalar_one())
        before_columns = int(db.execute(select(func.count(ColumnDict.id))).scalar_one())
        before_named = int(
            db.execute(
                select(func.count(ColumnDict.id)).where(ColumnDict.business_name.is_not(None))
            ).scalar_one()
        )
        before_reviewed = int(
            db.execute(
                select(func.count(ColumnDict.id)).where(ColumnDict.review_status.in_((1, 3)))
            ).scalar_one()
        )
        before_enum_flags = int(
            db.execute(
                select(func.count(ColumnDict.id)).where(ColumnDict.is_enum == 1)
            ).scalar_one()
        )

    result = client.post(
        "/api/admin/dict/sync", headers=admin_headers, json={"dsId": 1}
    ).json()
    assert result["code"] == 0, result
    assert result["data"]["tables"] >= 9
    assert result["data"]["columns"] >= 57

    with PlatformSession() as db:
        after_tables = int(db.execute(select(func.count(TableDict.id))).scalar_one())
        after_columns = int(db.execute(select(func.count(ColumnDict.id))).scalar_one())
        after_named = int(
            db.execute(
                select(func.count(ColumnDict.id)).where(ColumnDict.business_name.is_not(None))
            ).scalar_one()
        )
        after_reviewed = int(
            db.execute(
                select(func.count(ColumnDict.id)).where(ColumnDict.review_status.in_((1, 3)))
            ).scalar_one()
        )
        after_enum_flags = int(
            db.execute(
                select(func.count(ColumnDict.id)).where(ColumnDict.is_enum == 1)
            ).scalar_one()
        )

    assert after_tables == before_tables
    assert after_columns == before_columns
    assert after_named == before_named, "同步不能清空人工中文名"
    assert after_reviewed == before_reviewed, "同步不能重置审核状态"
    assert after_enum_flags == before_enum_flags, "同步不能重置 enum 标记"


# ---------- AI 补中文名 + 批量审核（mock LLM） ----------
def test_ai_suggest_and_batch_approve(client, admin_headers, monkeypatch, restore_c_bdzz):
    fields = ["bdzzh", "jldbh", "sbxh", "anzrq", "bzzt", "bz"]
    names = {
        "bdzzh": "表计装置编号",
        "jldbh": "计量点编号",
        "sbxh": "设备型号",
        "anzrq": "安装日期",
        "bzzt": "装置状态",
        "bz": "备注",
    }

    # 用当前库状态动态取待审字段（不写死 6 个，避免被联调/迁移改动影响）
    columns_before = client.get(
        "/api/admin/dict/columns?tableName=c_bdzz", headers=admin_headers
    ).json()["data"]["list"]
    pending_before = [column for column in columns_before if column["reviewStatus"] == 0]
    if not pending_before:
        pytest.skip("c_bdzz 当前没有待审字段（可能已被联调审核完）")

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        payload = {
            "tableCn": "表计装置信息表",
            "fields": [
                {"name": name, "cn": names[name], "confidence": "high"} for name in fields
            ],
        }
        return LlmResult(
            content=json.dumps(payload, ensure_ascii=False),
            prompt_tokens=100,
            completion_tokens=50,
            elapsed_ms=1,
            ok=True,
            model="fake",
        )

    monkeypatch.setattr("app.services.dict_service.llm_client.chat", fake_chat)

    suggested = client.post(
        "/api/admin/dict/ai-suggest",
        headers=admin_headers,
        json={"tableNames": ["c_bdzz"]},
    ).json()["data"]
    assert suggested["fieldsUpdated"] == len(pending_before)

    columns = client.get(
        "/api/admin/dict/columns?tableName=c_bdzz", headers=admin_headers
    ).json()["data"]["list"]
    pending = [column for column in columns if column["reviewStatus"] == 0]
    assert len(pending) == len(pending_before)
    assert all(column["aiSuggest"] for column in pending)

    approved = client.post(
        "/api/admin/dict/columns/batch-review",
        headers=admin_headers,
        json={
            "ids": [column["id"] for column in pending],
            "reviewStatus": 1,
            "acceptAiSuggest": True,
        },
    ).json()["data"]
    assert approved["updated"] == len(pending)

    # schema_context 必须立即生效（中文名进 prompt、字段进白名单）
    whitelist = schema_context.get_whitelist()
    assert {"bdzzh", "jldbh", "sbxh", "anzrq", "bzzt", "bz"} <= whitelist["c_bdzz"]
    schema_text = schema_context.build_schema_text(table_names=["c_bdzz"])
    pending_names = {column["columnName"] for column in pending}
    if "sbxh" in pending_names:
        assert "设备型号" in schema_text


# ---------- 枚举采样 + AI 标注（mock LLM） ----------
def test_enum_sample_and_ai_label(client, admin_headers, monkeypatch, restore_c_tq_gds):
    sampled = client.post(
        "/api/admin/enums/sample",
        headers=admin_headers,
        json={"tableName": "c_tq", "columnName": "gds"},
    ).json()["data"]
    assert sampled["skipped"] is False
    assert sampled["sampled"] == 5

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        payload = {
            "labels": [
                {"value": "YC", "label": "测试城东", "confidence": "high"},
                {"value": "CN", "label": "测试城南", "confidence": "high"},
                {"value": "XC", "label": "测试新城", "confidence": "high"},
                {"value": "BH", "label": "测试滨海", "confidence": "high"},
                {"value": "LA", "label": "测试临安", "confidence": "high"},
            ]
        }
        return LlmResult(
            content=json.dumps(payload, ensure_ascii=False),
            prompt_tokens=100,
            completion_tokens=30,
            elapsed_ms=1,
            ok=True,
            model="fake",
        )

    monkeypatch.setattr("app.services.enum_service.llm_client.chat", fake_chat)
    labeled = client.post(
        "/api/admin/enums/ai-label",
        headers=admin_headers,
        json={"tableName": "c_tq", "columnName": "gds"},
    ).json()["data"]
    assert labeled["updated"] == 5
    assert labeled["tokensUsed"] > 0


# ---------- M5 P0 回归：参数别名 / 空名不覆盖 / 职责隔离 ----------
def _get_column(column_id: int) -> dict:
    with PlatformSession() as db:
        row = db.get(ColumnDict, column_id)
        return {
            "id": row.id,
            "table_name": row.table_name,
            "column_name": row.column_name,
            "business_name": row.business_name,
            "ai_suggest": row.ai_suggest,
            "review_status": row.review_status,
            "is_enum": row.is_enum,
        }


def test_table_name_filter_accepts_camel_and_snake(client, admin_headers):
    """P0-1：?tableName= 与 ?table_name= 都必须生效，不能返回全量。"""
    camel = client.get(
        "/api/admin/dict/columns?tableName=c_bdzz&page=1&size=20", headers=admin_headers
    ).json()["data"]
    snake = client.get(
        "/api/admin/dict/columns?table_name=c_bdzz&page=1&size=20", headers=admin_headers
    ).json()["data"]
    assert camel["total"] == 6, f"tableName 过滤失效，返回 {camel['total']} 行"
    assert snake["total"] == 6, f"table_name 过滤失效，返回 {snake['total']} 行"


def test_unknown_query_param_returns_400(client, admin_headers):
    """P0-1 兜底：不认识的查询参数必须 400，不能静默忽略后返回全量。"""
    response = client.get(
        "/api/admin/dict/columns?tablename=c_bdzz&page=1&size=20", headers=admin_headers
    )
    body = response.json()
    assert body["code"] == 400
    assert "不支持的查询参数" in body["msg"]


def test_harmless_cache_busting_params_are_ignored(client, admin_headers):
    """缓存戳/埋点参数（_t/t/timestamp/_）放行，不参与查询也不报错。"""
    response = client.get(
        "/api/admin/dict/columns?tableName=c_bdzz&_t=1&t=2&timestamp=3&_=4",
        headers=admin_headers,
    ).json()
    assert response["code"] == 0
    assert response["data"]["total"] == 6


def test_null_or_empty_business_name_does_not_clear(client, admin_headers):
    """P0-2：businessName 传 null / "" 视为不更新；只有 clearBusinessName 才清空。"""
    # 找一个已审核且有中文名的字段
    with PlatformSession() as db:
        row = db.scalars(
            select(ColumnDict).where(
                ColumnDict.review_status.in_((1, 3)), ColumnDict.business_name.is_not(None)
            )
        ).first()
        target = _get_column(row.id)
    original_name = target["business_name"]

    response = client.put(
        f"/api/admin/dict/columns/{target['id']}",
        headers=admin_headers,
        json={"businessName": None, "aiSuggest": None, "reviewStatus": target["review_status"]},
    ).json()
    assert response["code"] == 0, response
    assert _get_column(target["id"])["business_name"] == original_name

    response = client.put(
        f"/api/admin/dict/columns/{target['id']}",
        headers=admin_headers,
        json={"businessName": "", "reviewStatus": target["review_status"]},
    ).json()
    assert response["code"] == 0, response
    assert _get_column(target["id"])["business_name"] == original_name

    # 显式 clearBusinessName 才允许清空；清完立刻恢复
    cleared = client.put(
        f"/api/admin/dict/columns/{target['id']}",
        headers=admin_headers,
        json={"reviewStatus": 0, "clearBusinessName": True},
    ).json()
    assert cleared["code"] == 0
    assert _get_column(target["id"])["business_name"] is None

    client.put(
        f"/api/admin/dict/columns/{target['id']}",
        headers=admin_headers,
        json={"businessName": original_name, "reviewStatus": target["review_status"]},
    )


def test_partial_update_keeps_other_fields(client, admin_headers):
    """只传 reviewStatus 不动名字；只传 businessName 不动状态。"""
    with PlatformSession() as db:
        row = db.scalars(
            select(ColumnDict).where(
                ColumnDict.review_status.in_((1, 3)), ColumnDict.business_name.is_not(None)
            )
        ).first()
        target = _get_column(row.id)
    original_name = target["business_name"]
    original_status = target["review_status"]

    client.put(
        f"/api/admin/dict/columns/{target['id']}",
        headers=admin_headers,
        json={"reviewStatus": 0},
    )
    after = _get_column(target["id"])
    assert after["business_name"] == original_name
    assert after["review_status"] == 0

    client.put(
        f"/api/admin/dict/columns/{target['id']}",
        headers=admin_headers,
        json={"businessName": original_name},
    )
    after = _get_column(target["id"])
    assert after["business_name"] == original_name
    assert after["review_status"] == 0

    client.put(
        f"/api/admin/dict/columns/{target['id']}",
        headers=admin_headers,
        json={"reviewStatus": original_status},
    )


def test_ai_suggest_never_touches_business_name(client, admin_headers, monkeypatch, restore_c_bdzz):
    """职责隔离：ai-suggest 只写 ai_suggest，不动 business_name。"""
    with PlatformSession() as db:
        before = {
            row.id: row.business_name
            for row in db.scalars(
                select(ColumnDict).where(ColumnDict.table_name == "c_bdzz")
            ).all()
        }
        pending_count = int(
            db.execute(
                select(func.count(ColumnDict.id)).where(
                    ColumnDict.table_name == "c_bdzz", ColumnDict.review_status == 0
                )
            ).scalar_one()
        )
    if pending_count == 0:
        pytest.skip("c_bdzz 当前没有待审字段")

    def fake_chat(messages, json_mode=True, call_type="GENERATE", session_id=None):
        payload = {
            "tableCn": "表计装置信息表",
            "fields": [
                {"name": name, "cn": f"测试{name}", "confidence": "high"}
                for name in ("bdzzh", "jldbh", "sbxh", "anzrq", "bzzt", "bz")
            ],
        }
        return LlmResult(
            content=json.dumps(payload, ensure_ascii=False),
            prompt_tokens=10,
            completion_tokens=5,
            elapsed_ms=1,
            ok=True,
            model="fake",
        )

    monkeypatch.setattr("app.services.dict_service.llm_client.chat", fake_chat)
    suggested = client.post(
        "/api/admin/dict/ai-suggest",
        headers=admin_headers,
        json={"tableNames": ["c_bdzz"]},
    ).json()["data"]
    assert suggested["fieldsUpdated"] == pending_count

    with PlatformSession() as db:
        after = {
            row.id: row.business_name
            for row in db.scalars(
                select(ColumnDict).where(ColumnDict.table_name == "c_bdzz")
            ).all()
        }
    assert after == before, "ai-suggest 不允许改动 business_name"


def test_batch_review_default_does_not_fill_name(client, admin_headers, restore_c_bdzz):
    """batch-review 默认只改状态；acceptAiSuggest=true 才复制 AI 草案。"""
    with PlatformSession() as db:
        rows = db.scalars(
            select(ColumnDict).where(
                ColumnDict.table_name == "c_bdzz",
                ColumnDict.review_status == 0,
                ColumnDict.business_name.is_(None),
            )
        ).all()
        pending = [(row.id, row.ai_suggest) for row in rows]
    if not pending:
        pytest.skip("c_bdzz 当前没有带 AI 草案的待审字段（可能已被联调审核）")
    ids = [item[0] for item in pending]

    result = client.post(
        "/api/admin/dict/columns/batch-review",
        headers=admin_headers,
        json={"ids": ids, "reviewStatus": 1},
    ).json()["data"]
    assert result["updated"] == 0
    assert result["skipped"] == len(ids)
    with PlatformSession() as db:
        for column_id, _ in pending:
            assert db.get(ColumnDict, column_id).business_name is None

    result = client.post(
        "/api/admin/dict/columns/batch-review",
        headers=admin_headers,
        json={"ids": ids, "reviewStatus": 1, "acceptAiSuggest": True},
    ).json()["data"]
    assert result["updated"] == len(ids)
    assert result["acceptedAiSuggest"] == len(ids)
    with PlatformSession() as db:
        for column_id, ai_suggest in pending:
            assert db.get(ColumnDict, column_id).business_name == ai_suggest


# ---------- 存为范例（M5 闭环） ----------
def _create_chat_pair(
    operator: str,
    question: str,
    sql: str,
    exec_status: str = "OK",
    tables: tuple[str, ...] = ("c_khxx",),
) -> tuple[int, int]:
    """造一条 USER + ASSISTANT 消息对，返回 (session_id, assistant_message_id)。"""
    with PlatformSession() as db:
        session = ChatSession(title=question[:20], operator_name=operator, message_count=2)
        db.add(session)
        db.flush()
        user = ChatMessage(
            session_id=session.id, role="USER", operator_name=operator, question=question
        )
        assistant = ChatMessage(
            session_id=session.id,
            role="ASSISTANT",
            operator_name=operator,
            question=question,
            sql_text=sql,
            tables_used=list(tables),
            exec_status=exec_status,
        )
        db.add_all([user, assistant])
        db.commit()
        return session.id, assistant.id


def _cleanup_chat(session_id: int, question: str | None = None) -> None:
    with PlatformSession() as db:
        if question:
            db.execute(delete(SqlExample).where(SqlExample.question == question))
        db.execute(delete(ChatMessage).where(ChatMessage.session_id == session_id))
        session = db.get(ChatSession, session_id)
        if session is not None:
            db.delete(session)
        db.commit()


def test_save_example_from_message(client):
    """从助手消息存范例：question 取 USER 原文、source/verified/tables/domain 正确。"""
    operator = "M5存范例员"
    question = "测试存范例的问题？"
    sql = "SELECT khbh FROM c_khxx LIMIT 5"
    session_id, message_id = _create_chat_pair(operator, question, sql)
    try:
        token = client.post(
            "/api/auth/login",
            json={"password": "sqlgen@2026", "operatorName": operator},
        ).json()["data"]["token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.post(
            f"/api/chat/messages/{message_id}/save-example",
            headers=headers,
            json={"domain": "客户档案"},
        ).json()
        assert response["code"] == 0, response
        example_id = response["data"]["exampleId"]

        with PlatformSession() as db:
            row = db.get(SqlExample, example_id)
            assert row is not None
            assert row.source == "GENERATED"
            assert row.verified == 1
            assert row.question == question
            assert row.domain == "客户档案"
            assert row.tables_used == "c_khxx"
            assert row.enabled == 1
    finally:
        _cleanup_chat(session_id, question)


def test_save_example_idempotent(client):
    """同一个 messageId 重复保存：返回同一个 exampleId，不插重复数据。"""
    operator = "M5幂等员"
    question = "幂等测试问题？"
    sql = "SELECT khmc FROM c_khxx LIMIT 3"
    session_id, message_id = _create_chat_pair(operator, question, sql)
    try:
        token = client.post(
            "/api/auth/login",
            json={"password": "sqlgen@2026", "operatorName": operator},
        ).json()["data"]["token"]
        headers = {"Authorization": f"Bearer {token}"}

        first = client.post(
            f"/api/chat/messages/{message_id}/save-example", headers=headers, json={}
        ).json()
        second = client.post(
            f"/api/chat/messages/{message_id}/save-example", headers=headers, json={}
        ).json()
        assert first["code"] == 0 and second["code"] == 0
        assert first["data"]["exampleId"] == second["data"]["exampleId"]

        with PlatformSession() as db:
            count = db.execute(
                select(func.count(SqlExample.id)).where(
                    SqlExample.question == question, SqlExample.source == "GENERATED"
                )
            ).scalar_one()
        assert int(count) == 1
    finally:
        _cleanup_chat(session_id, question)


# ---------- 评测脚本的判定函数（不调大模型） ----------
def test_eval_helpers():
    from app.tools import eval_run

    assert eval_run._field_hit("SELECT a.qfje FROM c_ysdf a", ["c_ysdf.qfje"]) is True
    assert eval_run._field_hit("SELECT 1", ["c_ysdf.qfje"]) is False
    assert eval_run._contain_hit("SELECT qfje FROM c_ysdf", ["qfje"]) is True
    assert eval_run._contain_hit("SELECT 1", ["qfje"]) is False
