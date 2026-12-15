"""M8 口径作用域测试：同名不同库、库覆盖全局、全局兜底、demo 隔离。"""

import pytest
from sqlalchemy import delete, func, inspect, select

from app.core.db import PlatformSession, platform_engine
from app.models import Datasource, Glossary
from app.services.prompt_builder import build_glossary_text

TERM_PREFIX = "M8测试口径_"


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def _make_datasource(name_suffix: str) -> int:
    with PlatformSession() as db:
        row = Datasource(
            name="M8测试库_" + name_suffix,
            db_type="mysql",
            jdbc_url="mysql+pymysql://u:p@127.0.0.1:3306/demo_marketing",
            username="u",
            password_enc="p",
            db_schema="demo_marketing",
            display_name="M8测试库" + name_suffix,
            enabled=1,
            is_default=0,
        )
        db.add(row)
        db.commit()
        return row.id


def _cleanup(ds_id: int | None = None) -> None:
    with PlatformSession() as db:
        db.execute(delete(Glossary).where(Glossary.term.like(TERM_PREFIX + "%")))
        if ds_id is not None:
            db.execute(delete(Datasource).where(Datasource.id == ds_id))
        db.commit()


def _add_glossary(term: str, ds_id: int, sql_hint: str) -> int:
    with PlatformSession() as db:
        row = Glossary(
            term=term, definition="测试定义", sql_hint=sql_hint, enabled=1, ds_id=ds_id
        )
        db.add(row)
        db.commit()
        return row.id


def test_glossary_migration_scope_and_index():
    """0004 后：demo 17 条全部 ds_id=1，唯一键是 (term, ds_id)。"""
    with PlatformSession() as db:
        rows = db.execute(select(Glossary.ds_id, func.count(Glossary.id)).group_by(Glossary.ds_id)).all()
        counts = {int(ds_id): int(count) for ds_id, count in rows}
        assert counts.get(1) == 17
        assert counts.get(0, 0) == 0
    inspector = inspect(platform_engine)
    index_names = {item["name"] for item in inspector.get_indexes("t_glossary")}
    assert "uk_term_ds" in index_names
    assert "uk_term" not in index_names
    column = next(
        item for item in inspector.get_columns("t_glossary") if item["name"] == "ds_id"
    )
    assert column["nullable"] is False


def test_glossary_same_term_different_ds(client):
    """同一个 term 在 ds=0（全局）和 ds=2（库专属）都能插入，不冲突。"""
    ds_id = _make_datasource("同名")
    term = TERM_PREFIX + "同名术语"
    try:
        headers = _admin_headers(client)
        global_resp = client.post(
            "/api/admin/glossary",
            headers=headers,
            json={"term": term, "definition": "全局定义", "sqlHint": "global > 0", "dsId": 0},
        ).json()
        assert global_resp["code"] == 0, global_resp

        ds_resp = client.post(
            "/api/admin/glossary",
            headers=headers,
            json={"term": term, "definition": "库定义", "sqlHint": "ds = 2", "dsId": ds_id},
        ).json()
        assert ds_resp["code"] == 0, ds_resp

        listing = client.get(
            f"/api/admin/glossary?keyword={term}&scope=all&size=50", headers=headers
        ).json()["data"]["list"]
        same_term = [item for item in listing if item["term"] == term]
        assert {item["dsId"] for item in same_term} == {0, ds_id}
        assert {item["scope"] for item in same_term} == {"GLOBAL", "KB"}
    finally:
        _cleanup(ds_id)


def test_glossary_ds_overrides_global(client):
    """同 term：库专属的 sql_hint 覆盖全局。"""
    ds_id = _make_datasource("覆盖")
    term = TERM_PREFIX + "欠费"
    try:
        _add_glossary(term, 0, "全局口径：qfje > 0")
        _add_glossary(term, ds_id, "库口径：rcvbl_amt - rcved_amt")
        text, lines = build_glossary_text(f"统计{term}情况", ds_id=ds_id)
        assert "库口径" in text
        assert "全局口径" not in text
        assert any(term in line for line in lines)
    finally:
        _cleanup(ds_id)


def test_glossary_global_fallback(client):
    """库专属没有的 term，用全局口径兜底。"""
    ds_id = _make_datasource("兜底")
    term = TERM_PREFIX + "环比"
    try:
        _add_glossary(term, 0, "全局口径：(本期-上期)/上期")
        text, _ = build_glossary_text(f"算一下{term}", ds_id=ds_id)
        assert "全局口径" in text
        assert term in text
    finally:
        _cleanup(ds_id)


def test_glossary_demo_still_isolated(client):
    """ds=1（demo）会话不会注入别的库的专属口径。"""
    ds_id = _make_datasource("隔离")
    term = TERM_PREFIX + "专属术语"
    try:
        _add_glossary(term, ds_id, "只属于测试库的口径")
        text_demo, _ = build_glossary_text(f"查一下{term}", ds_id=1)
        assert "只属于测试库的口径" not in text_demo
        text_ds, _ = build_glossary_text(f"查一下{term}", ds_id=ds_id)
        assert "只属于测试库的口径" in text_ds
    finally:
        _cleanup(ds_id)
