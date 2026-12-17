"""按 ds_id 缓存业务库只读连接池单元测试。"""

from types import SimpleNamespace

from sqlalchemy.pool import QueuePool

from app.core.config import settings
from app.services import datasource_service, exec_verifier


def _make_fake_ds(
    ds_id: int = 2,
    jdbc_url: str = "mysql+pymysql://epmp_ro:***@127.0.0.1:3306/epmp_mock",
    username: str = "epmp_ro",
    password_enc: str = "enc-v1",
    db_schema: str = "epmp_mock",
):
    return SimpleNamespace(
        id=ds_id,
        jdbc_url=jdbc_url,
        username=username,
        password_enc=password_enc,
        db_schema=db_schema,
    )


class _DummyEngine:
    def __init__(self, label: str):
        self.label = label
        self.disposed = False
        self.closed_connections = 0

    def dispose(self) -> None:
        self.disposed = True

    def raw_connection(self):
        engine = self

        class _DummyCursor:
            description = [("ok",)]

            def execute(self, sql: str) -> None:
                self.last_sql = sql

            def fetchmany(self, n: int):
                return [(1,)]

            def close(self) -> None:
                pass

        class _DummyConn:
            def cursor(self):
                return _DummyCursor()

            def close(self) -> None:
                engine.closed_connections += 1

        return _DummyConn()


def test_get_business_engine_caches_and_rebuilds_on_config_change(monkeypatch):
    datasource_service.dispose_all_business_engines()
    current_ds = _make_fake_ds(ds_id=2, password_enc="enc-v1")
    created: list[_DummyEngine] = []

    monkeypatch.setattr(datasource_service, "get_datasource", lambda ds_id: current_ds)

    def _fake_create(ds):
        eng = _DummyEngine(f"ds-{ds.id}-{len(created) + 1}")
        created.append(eng)
        return eng

    monkeypatch.setattr(datasource_service, "_create_pooled_business_engine", _fake_create)

    try:
        e1 = datasource_service.get_business_engine(2)
        e2 = datasource_service.get_business_engine(2)
        assert e1 is e2
        assert len(created) == 1
        assert not e1.disposed

        # 修改密码密文（模拟配置变更）→ 自动重建并释放旧连接池
        current_ds = _make_fake_ds(ds_id=2, password_enc="enc-v2")
        e3 = datasource_service.get_business_engine(2)
        assert e3 is not e1
        assert len(created) == 2
        assert e1.disposed is True
        assert e3.disposed is False

        # 手动失效
        assert datasource_service.invalidate_business_engine(2) is True
        assert e3.disposed is True
        assert datasource_service.invalidate_business_engine(2) is False
    finally:
        datasource_service.dispose_all_business_engines()


def test_dispose_all_business_engines(monkeypatch):
    datasource_service.dispose_all_business_engines()
    ds_map = {1: _make_fake_ds(ds_id=1), 2: _make_fake_ds(ds_id=2)}
    created: list[_DummyEngine] = []

    monkeypatch.setattr(datasource_service, "get_datasource", lambda ds_id: ds_map[ds_id])

    def _fake_create(ds):
        eng = _DummyEngine(f"ds-{ds.id}")
        created.append(eng)
        return eng

    monkeypatch.setattr(datasource_service, "_create_pooled_business_engine", _fake_create)

    try:
        datasource_service.get_business_engine(1)
        datasource_service.get_business_engine(2)
        assert len(created) == 2

        count = datasource_service.dispose_all_business_engines()
        assert count == 2
        assert all(eng.disposed for eng in created)
        assert datasource_service.dispose_all_business_engines() == 0
    finally:
        datasource_service.dispose_all_business_engines()


def test_exec_verifier_fetch_reuses_pooled_engine_without_disposing(monkeypatch):
    dummy = _DummyEngine("pooled-ds-2")
    monkeypatch.setattr(datasource_service, "get_business_engine", lambda ds_id: dummy)

    cols, rows = exec_verifier._fetch("SELECT 1 AS ok", ds_id=2)
    assert cols == ["ok"]
    assert rows == [(1,)]
    assert dummy.closed_connections == 1
    assert dummy.disposed is False


def test_pooled_engine_configuration(monkeypatch):
    fake_ds = _make_fake_ds(ds_id=2)
    monkeypatch.setattr(datasource_service, "decrypt_secret", lambda _: "epmp_ro_2026")
    engine = datasource_service._create_pooled_business_engine(fake_ds)
    try:
        assert isinstance(engine.pool, QueuePool)
        assert engine.pool._pre_ping is True
        assert engine.pool.size() == datasource_service._BUSINESS_POOL_SIZE
        assert engine.pool._max_overflow == 0
        assert engine.pool._recycle == datasource_service._BUSINESS_POOL_RECYCLE_SECONDS
        assert engine.url.password == "epmp_ro_2026"
        assert engine.url.query.get("charset") == "utf8mb4"
        assert datasource_service.business_connect_args()["read_timeout"] == settings.db_ro_read_timeout
    finally:
        engine.dispose()
