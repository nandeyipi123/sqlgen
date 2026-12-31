"""知识库（多知识库）前台接口：供前端顶部下拉框选择。

docs/17 §4.3：知识库 = 数据源，前端显示 "营销库(epmp)" 这类选项。
"""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from app.core import app_config
from app.core.db import PlatformSession
from app.core.response import api_success
from app.core.security import TokenInfo, require_any_token
from app.models import Datasource, TableDict
from app.services.schema_context import POOL_CORE

router = APIRouter(tags=["知识库"])
MYSQL_NOT_USED = None
EXEC_MODES = ("AUTO", "SCHEMA", "MANUAL", "OFF")


@router.get("/knowledge-bases", summary="知识库列表（前台选择器）")
def list_knowledge_bases(token: TokenInfo = Depends(require_any_token)):
    """返回启用中的知识库：id/name/displayName/poolTableCount/isDefault/enabled + 试跑档位。

    管理端顶部选择器只有 adminToken 时也要能读列表（M31），因此接受普通/管理员任意有效 token。
    """
    global_mode = (app_config.load_app_config().get("exec_verify_mode") or "AUTO").upper()
    with PlatformSession() as db:
        rows = db.scalars(
            select(Datasource)
            .where(Datasource.enabled == 1)
            .order_by(Datasource.is_default.desc(), Datasource.sort_no, Datasource.id)
        ).all()
        counts = dict(
            db.execute(
                select(TableDict.ds_id, func.count(TableDict.id))
                .where(TableDict.pool_status == POOL_CORE)
                .group_by(TableDict.ds_id)
            ).all()
        )
        schema_rows = db.execute(
            select(TableDict.ds_id, TableDict.schema_name)
            .where(TableDict.schema_name != "")
            .distinct()
        ).all()
    schemas_by_ds: dict[int, set[str]] = {}
    for ds_id_val, schema_name in schema_rows:
        cleaned = (schema_name or "").strip()
        if cleaned:
            schemas_by_ds.setdefault(int(ds_id_val), set()).add(cleaned)
    items = []
    for row in rows:
        effective = (row.exec_verify_mode or global_mode).upper()
        if effective not in EXEC_MODES:
            effective = "AUTO"
        raw_schemas = schemas_by_ds.get(row.id, set())
        default_schema = (row.db_schema or "").strip()
        ordered_schemas = sorted(
            raw_schemas,
            key=lambda s: (0 if default_schema and s.lower() == default_schema.lower() else 1, s.lower()),
        )
        items.append(
            {
                "id": row.id,
                "name": row.name,
                "displayName": row.display_name or row.name,
                "poolTableCount": int(counts.get(row.id, 0)),
                "isDefault": bool(row.is_default),
                "enabled": bool(row.enabled),
                # 库级档位（null=继承全局）与最终生效档位
                "execVerifyMode": row.exec_verify_mode,
                "effectiveExecVerifyMode": effective,
                # 多 Schema 支持
                "schemas": ordered_schemas,
                "schemaCount": len(ordered_schemas),
            }
        )
    return api_success(items)
