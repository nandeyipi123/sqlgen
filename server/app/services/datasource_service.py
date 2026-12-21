"""数据源管理：CRUD、连接测试、元数据同步（M3）。

设计：
- 平台库 t_datasource 存连接信息；密码用 Fernet 加密存 password_enc，接口只返回 ****
- 高频 SQL 试跑 / EXPLAIN 按 ds_id 缓存只读连接池（QueuePool，pool_size=2），数据源修改/删除或配置签名变化时自动失效释放
- 连接测试与元数据同步仍用一次性临时引擎（NullPool），用完立即 dispose，避免污染缓存池
- 同步只 UPSERT，**绝不覆盖人工维护过的数据**（中文名 / 审核状态 / 是否枚举 / 是否常用）
"""

import logging
import threading
import time
from collections import Counter

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.pool import NullPool

from app.core.crypto import decrypt_secret, encrypt_secret, mask_secret
from app.core.db import PlatformSession
from app.core.errors import BizError
from app.core.time_utils import now_shanghai
from app.core import app_config
from app.core.config import settings
from app.models import ColumnDict, Datasource, TableDict
from app.services.ddl_parser import ParsedDdl, first_sentence, parse_create_table, public_columns
from app.services.schema_context import schema_context

logger = logging.getLogger(__name__)

# 判断只读权限时的写权限关键字
_WRITE_KEYWORDS = ("INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "ALL PRIVILEGES")

# 按 ds_id 缓存的业务库只读连接池：{ds_id: (配置签名, Engine)}
# 配置签名含连接串/账号/密文密码/库名/读超时，即使绕过接口改表也能自动感知并重建
_BusinessEngineSig = tuple[str, str, str, str, int]
_business_engine_lock = threading.RLock()
_business_engines: dict[int, tuple[_BusinessEngineSig, Engine]] = {}
_BUSINESS_POOL_SIZE = 2
_BUSINESS_POOL_RECYCLE_SECONDS = 1800


# ---------- 查询 ----------
def list_datasources() -> list[dict]:
    """数据源列表（密码脱敏）。"""
    with PlatformSession() as db:
        rows = db.scalars(select(Datasource).order_by(Datasource.id)).all()
        return [_to_dict(row) for row in rows]


def get_datasource(ds_id: int) -> Datasource:
    """按 id 取数据源，不存在抛业务错误。"""
    with PlatformSession() as db:
        row = db.get(Datasource, ds_id)
        if row is None:
            raise BizError("数据源不存在")
        return row


def get_default_datasource() -> Datasource:
    """取默认数据源（没有默认就用第一条）。"""
    with PlatformSession() as db:
        row = db.scalars(
            select(Datasource).order_by(Datasource.is_default.desc(), Datasource.id).limit(1)
        ).first()
        if row is None:
            raise BizError("还没有配置数据源，请先在管理端添加")
        return row


# ---------- 连接 ----------
def _build_url(datasource: Datasource, password_override: str | None = None) -> URL:
    """把库里的连接串还原成可用的 SQLAlchemy URL（补上解密后的密码）。"""
    try:
        url = make_url(datasource.jdbc_url)
    except ArgumentError as exc:
        raise BizError(f"数据源连接串格式不正确：{exc}") from exc

    if not url.drivername.startswith("mysql"):
        raise BizError("目前只支持 MySQL 数据源")

    password = (
        password_override
        if password_override is not None
        else decrypt_secret(datasource.password_enc)
    )
    if password:
        url = url.set(password=password)
    # 统一 utf8mb4，避免中文乱码
    url = url.update_query_dict({"charset": "utf8mb4"})
    return url


def business_connect_args() -> dict:
    """业务库临时引擎的连接参数（M33 P0：补 read_timeout，与全局只读引擎一致，防慢查询挂死）。"""
    return {
        "connect_timeout": 5,
        "read_timeout": settings.db_ro_read_timeout,
    }


def create_business_engine(datasource: Datasource, password_override: str | None = None):
    """临时创建一个业务库引擎（NullPool，调用方负责 dispose）。"""
    return create_engine(
        _build_url(datasource, password_override),
        poolclass=NullPool,
        connect_args=business_connect_args(),
    )


def _business_engine_signature(datasource: Datasource) -> _BusinessEngineSig:
    """生成数据源连接配置签名，用于检测配置变化。"""
    return (
        datasource.jdbc_url or "",
        datasource.username or "",
        datasource.password_enc or "",
        datasource.db_schema or "",
        int(settings.db_ro_read_timeout),
    )


def _create_pooled_business_engine(datasource: Datasource) -> Engine:
    """创建带连接池的业务库只读引擎（与全局 ro_engine 参数对齐）。"""
    return create_engine(
        _build_url(datasource),
        pool_pre_ping=True,
        pool_size=_BUSINESS_POOL_SIZE,
        max_overflow=0,
        pool_recycle=_BUSINESS_POOL_RECYCLE_SECONDS,
        connect_args=business_connect_args(),
    )


def get_business_engine(ds_id: int) -> Engine:
    """按 ds_id 获取缓存的业务库只读连接池；配置变化时自动重建并释放旧池。"""
    datasource = get_datasource(ds_id)
    sig = _business_engine_signature(datasource)

    old_engine: Engine | None = None
    with _business_engine_lock:
        cached = _business_engines.get(ds_id)
        if cached is not None and cached[0] == sig:
            return cached[1]
        new_engine = _create_pooled_business_engine(datasource)
        if cached is not None:
            old_engine = cached[1]
        _business_engines[ds_id] = (sig, new_engine)

    if old_engine is not None:
        logger.info("数据源 ds_id=%s 连接配置已变更，已重建只读连接池并释放旧池", ds_id)
        try:
            old_engine.dispose()
        except Exception:  # noqa: BLE001
            logger.warning("释放旧只读连接池失败（ds_id=%s）", ds_id, exc_info=True)
    else:
        logger.info(
            "创建并缓存业务库只读连接池：ds_id=%s，pool_size=%s，pool_recycle=%ss",
            ds_id,
            _BUSINESS_POOL_SIZE,
            _BUSINESS_POOL_RECYCLE_SECONDS,
        )
    return new_engine


def invalidate_business_engine(ds_id: int) -> bool:
    """失效并释放指定 ds_id 的缓存只读连接池（数据源修改/删除时调用）。"""
    with _business_engine_lock:
        cached = _business_engines.pop(ds_id, None)
    if cached is None:
        return False
    _, engine = cached
    logger.info("失效并释放业务库只读连接池：ds_id=%s", ds_id)
    try:
        engine.dispose()
    except Exception:  # noqa: BLE001
        logger.warning("释放只读连接池失败（ds_id=%s）", ds_id, exc_info=True)
    return True


def dispose_all_business_engines() -> int:
    """释放全部缓存的业务库只读连接池（服务关闭时调用）。"""
    with _business_engine_lock:
        items = list(_business_engines.items())
        _business_engines.clear()
    for ds_id, (_, engine) in items:
        try:
            engine.dispose()
        except Exception:  # noqa: BLE001
            logger.warning("关闭只读连接池失败（ds_id=%s）", ds_id, exc_info=True)
    if items:
        logger.info("已释放 %s 个缓存的业务库只读连接池", len(items))
    return len(items)


def get_default_engine():
    """给枚举采样等场景用：返回 (数据源, 引擎)。"""
    datasource = get_default_datasource()
    return datasource, create_business_engine(datasource)


# ---------- CRUD ----------
EXEC_MODES = ("AUTO", "SCHEMA", "MANUAL", "OFF")


def _normalize_exec_mode(value: str | None) -> str | None:
    """库级试跑档位：None/空串 = 继承全局；否则必须是合法档位。"""
    if value is None:
        return None
    text = value.strip().upper()
    if not text:
        return None
    if text not in EXEC_MODES:
        raise BizError("库级试跑档位只能是 AUTO / SCHEMA / MANUAL / OFF，或传空表示继承全局")
    return text


def create_datasource(
    name: str,
    jdbc_url: str,
    username: str,
    password: str,
    db_schema: str,
    display_name: str | None = None,
    sort_no: int = 0,
    enabled: bool = True,
    is_default: bool | None = None,
    exec_verify_mode: str | None = None,
) -> dict:
    """新增数据源。密码加密存库，连接串里的密码统一存成 ***。"""
    name = (name or "").strip()
    jdbc_url = (jdbc_url or "").strip()
    username = (username or "").strip()
    db_schema = (db_schema or "").strip()
    if not name or not jdbc_url or not username or not db_schema:
        raise BizError("名称、连接串、账号、库名都不能为空")

    url = _normalize_stored_url(jdbc_url)
    with PlatformSession() as db:
        exists = db.scalars(select(Datasource)).first()
        make_default = is_default if is_default is not None else (exists is None)
        if make_default:
            for other in db.scalars(select(Datasource)).all():
                other.is_default = 0
        row = Datasource(
            name=name,
            db_type="mysql",
            jdbc_url=url,
            username=username,
            password_enc=encrypt_secret(password or ""),
            db_schema=db_schema,
            display_name=(display_name or name).strip() or name,
            sort_no=sort_no or 0,
            enabled=1 if enabled else 0,
            is_default=1 if make_default else 0,
            exec_verify_mode=_normalize_exec_mode(exec_verify_mode),
        )
        db.add(row)
        db.commit()
        result = {"id": row.id}
    schema_context.refresh()
    return result


def update_datasource(
    ds_id: int,
    name: str | None = None,
    jdbc_url: str | None = None,
    username: str | None = None,
    password: str | None = None,
    db_schema: str | None = None,
    display_name: str | None = None,
    sort_no: int | None = None,
    enabled: bool | None = None,
    is_default: bool | None = None,
    exec_verify_mode: str | None = None,
) -> dict:
    """修改数据源。password 传空表示不改密码；is_default=True 时其余数据源取消默认。"""
    with PlatformSession() as db:
        row = db.get(Datasource, ds_id)
        if row is None:
            raise BizError("数据源不存在")
        if name is not None:
            if not name.strip():
                raise BizError("数据源名称不能为空")
            row.name = name.strip()
        if jdbc_url is not None:
            row.jdbc_url = _normalize_stored_url(jdbc_url)
        if username is not None:
            row.username = username.strip()
        if db_schema is not None:
            row.db_schema = db_schema.strip()
        if display_name is not None:
            row.display_name = display_name.strip() or row.name
        if sort_no is not None:
            row.sort_no = sort_no
        if enabled is not None:
            row.enabled = 1 if enabled else 0
        if exec_verify_mode is not None:
            row.exec_verify_mode = _normalize_exec_mode(exec_verify_mode)
        if is_default:
            for other in db.scalars(select(Datasource).where(Datasource.id != ds_id)).all():
                other.is_default = 0
            row.is_default = 1
        if password is not None and password != "":
            row.password_enc = encrypt_secret(password)
        db.commit()
        result = _to_dict(row)
    invalidate_business_engine(ds_id)
    schema_context.refresh(ds_id)
    return result


def delete_datasource(ds_id: int) -> None:
    """删除数据源。若删的是默认数据源，把剩下的第一条设为默认。"""
    with PlatformSession() as db:
        row = db.get(Datasource, ds_id)
        if row is None:
            raise BizError("数据源不存在")
        was_default = bool(row.is_default)
        db.delete(row)
        db.flush()
        if was_default:
            next_row = db.scalars(select(Datasource).order_by(Datasource.id).limit(1)).first()
            if next_row is not None:
                next_row.is_default = 1
        db.commit()
    invalidate_business_engine(ds_id)
    # 字典跟着数据源走，但这里不删字典数据（防误删知识）；只是刷新上下文
    schema_context.refresh()


# ---------- 连接测试 ----------
def test_datasource(ds_id: int) -> dict:
    """试连数据源，返回 {ok, version, message, readOnly}。"""
    datasource = get_datasource(ds_id)
    engine = create_business_engine(datasource)
    try:
        with engine.connect() as connection:
            version = connection.execute(text("SELECT VERSION()")).scalar_one()
            grant_rows = connection.execute(text("SHOW GRANTS FOR CURRENT_USER()")).fetchall()
    except Exception as exc:  # noqa: BLE001 - 连接失败要变成可读提示
        logger.warning("数据源 %s 连接测试失败：%s", ds_id, exc)
        _mark_read_only_checked(ds_id, False)
        return {
            "ok": False,
            "version": None,
            "message": f"连接失败：{_short_error(exc)}",
            "readOnly": False,
        }
    finally:
        engine.dispose()

    grants = " ".join(str(row[0]) for row in grant_rows).upper()
    write_words = [word for word in _WRITE_KEYWORDS if word in grants]
    read_only = not write_words
    _mark_read_only_checked(ds_id, read_only)
    message = "连接成功；账号只有读权限" if read_only else (
        "连接成功，但账号包含写权限（" + "、".join(write_words) + "），建议换成只读账号"
    )
    return {"ok": True, "version": str(version), "message": message, "readOnly": read_only}


def _mark_read_only_checked(ds_id: int, read_only: bool) -> None:
    try:
        with PlatformSession() as db:
            row = db.get(Datasource, ds_id)
            if row is not None:
                row.read_only_checked = 1 if read_only else 0
                db.commit()
    except Exception:  # noqa: BLE001
        logger.warning("更新数据源只读校验标记失败（不影响测试结果）", exc_info=True)


# ---------- 同步 ----------
def sync_dictionary(ds_id: int) -> dict:
    """从业务库 information_schema 同步表/字段字典（UPSERT，保留人工数据）。"""
    started = time.perf_counter()
    datasource = get_datasource(ds_id)
    engine = create_business_engine(datasource)
    try:
        with engine.connect() as connection:
            table_rows = connection.execute(
                text(
                    """
                    SELECT TABLE_NAME AS table_name,
                           TABLE_COMMENT AS table_comment
                    FROM information_schema.tables
                    WHERE TABLE_SCHEMA = :schema
                      AND TABLE_TYPE IN ('BASE TABLE', 'VIEW')
                    ORDER BY TABLE_NAME
                    """
                ),
                {"schema": datasource.db_schema},
            ).mappings().all()
            column_rows = connection.execute(
                text(
                    """
                    SELECT TABLE_NAME AS table_name,
                           COLUMN_NAME AS column_name,
                           COLUMN_TYPE AS column_type,
                           COLUMN_COMMENT AS column_comment
                    FROM information_schema.columns
                    WHERE TABLE_SCHEMA = :schema
                    ORDER BY TABLE_NAME, ORDINAL_POSITION
                    """
                ),
                {"schema": datasource.db_schema},
            ).mappings().all()
    except Exception as exc:  # noqa: BLE001
        raise BizError(f"读取业务库元数据失败：{_short_error(exc)}") from exc
    finally:
        engine.dispose()

    if not table_rows:
        raise BizError(f"业务库 {datasource.db_schema} 里没有表，请检查库名是否正确")

    column_count = Counter(row["table_name"] for row in column_rows)
    now = now_shanghai()

    with PlatformSession() as db:
        existing_tables = {
            row.table_name: row
            for row in db.scalars(select(TableDict).where(TableDict.ds_id == ds_id)).all()
        }
        for info in table_rows:
            row = existing_tables.get(info["table_name"])
            comment = info["table_comment"] or None
            if row is None:
                db.add(
                    TableDict(
                        ds_id=ds_id,
                        table_name=info["table_name"],
                        table_comment=comment,
                        column_count=column_count.get(info["table_name"], 0),
                        # 连库同步进来的表默认纳入核心表池（M7：否则新库注入不到 prompt）
                        pool_status=1,
                        source="SYNC",
                        sync_at=now,
                    )
                )
            else:
                # 只更新数据库侧的原始信息；人工数据（business_name/is_common）一律不动
                if comment:
                    row.table_comment = comment
                row.column_count = column_count.get(info["table_name"], row.column_count)
                row.sync_at = now

        existing_columns = {
            (row.table_name, row.column_name): row
            for row in db.scalars(select(ColumnDict).where(ColumnDict.ds_id == ds_id)).all()
        }
        for info in column_rows:
            key = (info["table_name"], info["column_name"])
            row = existing_columns.get(key)
            comment = info["column_comment"] or None
            if row is None:
                db.add(
                    ColumnDict(
                        ds_id=ds_id,
                        table_name=info["table_name"],
                        column_name=info["column_name"],
                        data_type=info["column_type"],
                        column_comment=comment,
                        review_status=0,
                        is_enum=0,
                        sync_at=now,
                    )
                )
            else:
                # 保留 business_name / ai_suggest / review_status / is_enum
                row.data_type = info["column_type"]
                if comment:
                    row.column_comment = comment
                row.sync_at = now

        datasource_row = db.get(Datasource, ds_id)
        if datasource_row is not None:
            datasource_row.last_sync_at = now
        db.commit()

    # 字典变了，刷新内存上下文，下一次提问立即生效
    schema_context.refresh()
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    logger.info(
        "字典同步完成：数据源=%s，%s 张表，%s 个字段，耗时 %s ms",
        datasource.name,
        len(table_rows),
        len(column_rows),
        elapsed_ms,
    )
    return {"tables": len(table_rows), "columns": len(column_rows), "elapsedMs": elapsed_ms}


# ---------- 内部工具 ----------
def _normalize_stored_url(jdbc_url: str) -> str:
    """校验连接串并把密码替换成 *** 后存储。"""
    try:
        url = make_url(jdbc_url.strip())
    except ArgumentError as exc:
        raise BizError(
            "连接串格式不正确，应形如 mysql+pymysql://账号:密码@127.0.0.1:3306/库名"
        ) from exc
    if not url.drivername.startswith("mysql"):
        raise BizError("目前只支持 MySQL 数据源")
    if not url.database:
        raise BizError("连接串里缺少库名")
    return url.render_as_string(hide_password=True)


def _to_dict(row: Datasource) -> dict:
    """转接口 JSON（小驼峰，密码脱敏；连接串里的密码也替换成 ***）。"""
    global_mode = (
        app_config.load_app_config().get("exec_verify_mode") or "AUTO"
    ).upper()
    effective_mode = (row.exec_verify_mode or global_mode).upper()
    if effective_mode not in EXEC_MODES:
        effective_mode = "AUTO"
    return {
        "id": row.id,
        "name": row.name,
        "dbType": row.db_type,
        "jdbcUrl": _masked_url(row.jdbc_url),
        "username": row.username,
        "password": mask_secret(),
        "dbSchema": row.db_schema,
        "displayName": row.display_name or row.name,
        "sortNo": row.sort_no,
        "enabled": bool(row.enabled),
        "execVerifyMode": row.exec_verify_mode,
        "effectiveExecVerifyMode": effective_mode,
        "readOnlyChecked": bool(row.read_only_checked),
        "isDefault": bool(row.is_default),
        "lastSyncAt": row.last_sync_at.strftime("%Y-%m-%d %H:%M:%S") if row.last_sync_at else None,
        "createdAt": row.created_at.strftime("%Y-%m-%d %H:%M:%S") if row.created_at else None,
    }


def _masked_url(raw: str) -> str:
    """把连接串里的密码替换成 ***（防泄漏）。"""
    try:
        return make_url(raw).render_as_string(hide_password=True)
    except Exception:  # noqa: BLE001 - 格式异常就原样返回，别让列表接口崩
        return raw


def _short_error(exc: Exception) -> str:
    """把异常压成一句话，方便展示。"""
    message = str(getattr(exc, "orig", exc))
    return " ".join(message.split())[:300]


# ---------- 单表 DDL 导入（M19） ----------
def _struct_engine():
    """本地结构库写连接（仅用于导入表结构，不用于业务查询）。"""
    try:
        url = make_url(settings.db_struct_url)
    except ArgumentError as exc:
        raise BizError(f"DB_STRUCT_URL 配置不正确：{exc}") from exc
    return create_engine(url, poolclass=NullPool, connect_args={"connect_timeout": 5})


def struct_schema_name() -> str:
    """DB_STRUCT_URL 里的库名。"""
    try:
        return make_url(settings.db_struct_url).database or ""
    except ArgumentError as exc:
        raise BizError(f"DB_STRUCT_URL 配置不正确：{exc}") from exc


def _table_exists_in_schema(engine, schema: str, table: str) -> bool:
    with engine.connect() as connection:
        row = connection.execute(
            text(
                """
                SELECT COUNT(*) FROM information_schema.tables
                WHERE TABLE_SCHEMA = :schema AND TABLE_NAME = :table
                """
            ),
            {"schema": schema, "table": table},
        ).scalar_one()
    return int(row) > 0


def _dict_table_payload(row: TableDict, column_count: int) -> dict:
    return {
        "id": row.id,
        "dsId": row.ds_id,
        "tableName": row.table_name,
        "businessName": row.business_name,
        "tableComment": row.table_comment,
        "columnCount": column_count,
        "poolStatus": row.pool_status,
        "source": row.source,
    }


def preview_ddl(ds_id: int, ddl: str) -> dict:
    """解析 DDL 并返回预览（不写库）。"""
    datasource = get_datasource(ds_id)
    parsed: ParsedDdl = parse_create_table(ddl)
    target_schema = datasource.db_schema
    warnings = list(parsed.warnings)

    struct_schema = struct_schema_name()
    if target_schema != struct_schema:
        warnings.append(
            f"当前数据源库名 {target_schema} ≠ 本地结构库 {struct_schema}，导入时会被拒绝"
        )

    with PlatformSession() as db:
        exists_in_dict = (
            db.scalars(
                select(TableDict).where(
                    TableDict.ds_id == ds_id, TableDict.table_name == parsed.table_name
                )
            ).first()
            is not None
        )

    exists_in_struct = False
    try:
        engine = _struct_engine()
        try:
            exists_in_struct = _table_exists_in_schema(engine, struct_schema, parsed.table_name)
        finally:
            engine.dispose()
    except Exception as exc:  # noqa: BLE001 - 预览不阻断，给 warning
        warnings.append(f"本地结构库连接失败：{_short_error(exc)}")

    return {
        "tableName": parsed.table_name,
        "tableComment": parsed.table_comment,
        "columnCount": len(parsed.columns),
        "columns": public_columns(parsed),
        "warnings": warnings,
        "existsInDict": exists_in_dict,
        "existsInStructDb": exists_in_struct,
        "targetSchema": target_schema,
    }


def import_ddl(ds_id: int, ddl: str, operator: str) -> dict:
    """单表 DDL 导入：在本地结构库建表 + 写字典（pool_status=1） + 刷新缓存。"""
    datasource = get_datasource(ds_id)
    struct_schema = struct_schema_name()
    if datasource.db_schema.strip() != struct_schema:
        raise BizError("当前数据源不是本地结构库，暂不支持 DDL 导入")

    parsed: ParsedDdl = parse_create_table(ddl)
    warnings = list(parsed.warnings)
    engine = _struct_engine()
    try:
        exists_before = _table_exists_in_schema(engine, struct_schema, parsed.table_name)
        try:
            with engine.begin() as connection:
                connection.execute(text(parsed.rebuilt_sql))
        except Exception as exc:  # noqa: BLE001
            raise BizError(f"建表失败：{_short_error(exc)}") from exc
        if not _table_exists_in_schema(engine, struct_schema, parsed.table_name):
            raise BizError("建表后校验失败：本地结构库中找不到该表")
    finally:
        engine.dispose()
    if exists_before:
        warnings.append(
            "本地结构库已存在同名表，已执行 CREATE TABLE IF NOT EXISTS（不会修改已有列结构）"
        )

    now = now_shanghai()
    with PlatformSession() as db:
        table = db.scalars(
            select(TableDict).where(
                TableDict.ds_id == ds_id, TableDict.table_name == parsed.table_name
            )
        ).first()
        table_comment = parsed.table_comment or None
        table_cn = first_sentence(parsed.table_comment)
        if table is None:
            table = TableDict(
                ds_id=ds_id,
                table_name=parsed.table_name,
                table_comment=table_comment,
                business_name=table_cn,
                column_count=len(parsed.columns),
                is_common=0,
                pool_status=1,
                source="MANUAL_DDL",
                sync_at=now,
            )
            db.add(table)
            db.flush()
        else:
            table.table_comment = table_comment or table.table_comment
            if not table.business_name and table_cn:
                table.business_name = table_cn
            table.column_count = len(parsed.columns)
            table.pool_status = 1
            table.source = "MANUAL_DDL"
            table.sync_at = now

        existing_columns = {
            row.column_name: row
            for row in db.scalars(
                select(ColumnDict).where(
                    ColumnDict.ds_id == ds_id,
                    ColumnDict.table_name == parsed.table_name,
                )
            ).all()
        }
        for column in parsed.columns:
            row = existing_columns.get(column.name)
            business_name = first_sentence(column.comment)
            if row is None:
                db.add(
                    ColumnDict(
                        ds_id=ds_id,
                        table_name=parsed.table_name,
                        column_name=column.name,
                        data_type=column.data_type,
                        column_comment=column.comment or None,
                        business_name=business_name,
                        review_status=1 if business_name else 0,
                        is_enum=0,
                        source="MANUAL_DDL",
                        sync_at=now,
                    )
                )
            else:
                # 已存在：更新注释/类型；保留人工中文名/审核状态/枚举标记
                row.data_type = column.data_type
                row.column_comment = column.comment or None
                row.source = "MANUAL_DDL"
                row.sync_at = now
        db.commit()
        payload = _dict_table_payload(table, len(parsed.columns))

    schema_context.refresh(ds_id)
    logger.info(
        "DDL 导入：操作人=%s，ds_id=%s，表=%s，字段数=%s，结构库建表=%s",
        operator,
        ds_id,
        parsed.table_name,
        len(parsed.columns),
        not exists_before,
    )
    return {
        "tableName": parsed.table_name,
        "created": not exists_before,
        "columnCount": len(parsed.columns),
        "poolStatus": 1,
        "dictTable": payload,
        "warnings": warnings,
    }
