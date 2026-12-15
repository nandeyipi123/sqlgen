"""管理端：数据源 CRUD、连接测试、字典同步（docs/04 §5.1）。"""

from fastapi import APIRouter, Depends

from app.core.response import api_success
from app.core.schemas import CamelModel
from app.core.security import require_admin
from app.services import datasource_service

router = APIRouter(prefix="/admin", tags=["管理端-数据源"], dependencies=[Depends(require_admin)])


class DatasourceCreate(CamelModel):
    """新增数据源入参。"""

    name: str = ""
    jdbc_url: str = ""
    username: str = ""
    password: str = ""
    db_schema: str = ""
    display_name: str | None = None
    sort_no: int = 0
    enabled: bool = True
    is_default: bool | None = None
    exec_verify_mode: str | None = None


class DatasourceUpdate(CamelModel):
    """修改数据源入参；password 留空表示不改。isDefault=true 会把它设为默认知识库。"""

    name: str | None = None
    jdbc_url: str | None = None
    username: str | None = None
    password: str | None = None
    db_schema: str | None = None
    display_name: str | None = None
    sort_no: int | None = None
    enabled: bool | None = None
    is_default: bool | None = None
    # 库级试跑档位：AUTO/SCHEMA/MANUAL/OFF；传 "" 表示继承全局
    exec_verify_mode: str | None = None


class DictSyncRequest(CamelModel):
    """字典同步入参；dsId 为空时用默认数据源。"""

    ds_id: int | None = None


@router.get("/datasources", summary="数据源列表")
def list_datasources():
    # 契约 §1.3：列表统一 {list, ...} 包装（数据源数量少，不分页）
    items = datasource_service.list_datasources()
    return api_success({"list": items, "total": len(items), "page": 1, "size": len(items)})


@router.post("/datasources", summary="新增数据源")
def create_datasource(request: DatasourceCreate):
    return api_success(
        datasource_service.create_datasource(
            name=request.name,
            jdbc_url=request.jdbc_url,
            username=request.username,
            password=request.password,
            db_schema=request.db_schema,
            display_name=request.display_name,
            sort_no=request.sort_no,
            enabled=request.enabled,
            is_default=request.is_default,
            exec_verify_mode=request.exec_verify_mode,
        )
    )


@router.put("/datasources/{ds_id}", summary="修改数据源")
def update_datasource(ds_id: int, request: DatasourceUpdate):
    return api_success(
        datasource_service.update_datasource(
            ds_id,
            name=request.name,
            jdbc_url=request.jdbc_url,
            username=request.username,
            password=request.password,
            db_schema=request.db_schema,
            display_name=request.display_name,
            sort_no=request.sort_no,
            enabled=request.enabled,
            is_default=request.is_default,
            exec_verify_mode=request.exec_verify_mode,
        )
    )


@router.delete("/datasources/{ds_id}", summary="删除数据源")
def delete_datasource(ds_id: int):
    datasource_service.delete_datasource(ds_id)
    return api_success(None)


class DdlRequest(CamelModel):
    ddl: str = ""


@router.post("/datasources/{ds_id}/ddl/preview", summary="预览单表 DDL（不写库）")
def preview_ddl(ds_id: int, request: DdlRequest):
    return api_success(datasource_service.preview_ddl(ds_id, request.ddl))


@router.post("/datasources/{ds_id}/ddl/import", summary="导入单表 DDL（建结构表 + 自动入池）")
def import_ddl(ds_id: int, request: DdlRequest, admin=Depends(require_admin)):
    return api_success(
        datasource_service.import_ddl(ds_id, request.ddl, operator=admin.name)
    )


@router.post("/datasources/{ds_id}/test", summary="测试数据源连接")
def test_datasource(ds_id: int):
    return api_success(datasource_service.test_datasource(ds_id))


@router.post("/dict/sync", summary="同步表/字段元数据")
def sync_dictionary(request: DictSyncRequest):
    ds_id = request.ds_id
    if ds_id is None:
        ds_id = datasource_service.get_default_datasource().id
    return api_success(datasource_service.sync_dictionary(ds_id))
