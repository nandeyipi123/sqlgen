"""前台只读字典接口（docs/04 §4）：只要 userToken。

查询参数同时兼容小驼峰/下划线；不认识的参数记 WARNING 后忽略（docs/04 §5.7 P0-1）。
"""

from fastapi import APIRouter, Depends, Request

from app.api.query_utils import QueryFilters, ensure_ds_id
from app.core.errors import BizError
from app.core.response import api_success
from app.core.security import require_user
from app.services import dict_service

router = APIRouter(prefix="/dict", tags=["字典查询"], dependencies=[Depends(require_user)])


@router.get("/schemas", summary="知识库 Schema 列表")
def list_schemas(request: Request):
    filters = QueryFilters(request, {"ds_id": ("dsId", "ds_id")})
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(dict_service.list_schemas(ds_id))


@router.get("/tables", summary="搜表")
def list_tables(request: Request):
    filters = QueryFilters(
        request,
        {
            "keyword": ("keyword",),
            "common_only": ("commonOnly", "common_only"),
            "ds_id": ("dsId", "ds_id"),
            "schema_name": ("schemaName", "schema_name"),
        },
    )
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(
        dict_service.public_tables(
            filters.str("keyword"),
            filters.bool("common_only"),
            ds_id,
            schema_name=filters.str("schema_name"),
        )
    )


@router.get("/tables/{table_name}/columns", summary="表详情 + 字段列表")
def list_table_columns(table_name: str, request: Request):
    filters = QueryFilters(
        request, {"keyword": ("keyword",), "ds_id": ("dsId", "ds_id")}
    )
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(dict_service.public_table_columns(table_name, filters.str("keyword"), ds_id))


@router.get("/columns", summary="跨表搜字段")
def search_columns(request: Request):
    filters = QueryFilters(
        request,
        {
            "keyword": ("keyword",),
            "limit": ("limit",),
            "ds_id": ("dsId", "ds_id"),
            "schema_name": ("schemaName", "schema_name"),
        },
    )
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(
        dict_service.public_search_columns(
            filters.str("keyword"),
            filters.int("limit", 50) or 50,
            ds_id,
            schema_name=filters.str("schema_name"),
        )
    )


# ---------- 前台速查（M15） ----------
@router.get("/enums/search", summary="枚举值反查（知道代码查含义）")
def search_enums(request: Request):
    filters = QueryFilters(
        request,
        {
            "keyword": ("keyword",),
            "limit": ("limit",),
            "ds_id": ("dsId", "ds_id"),
        },
    )
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(
        dict_service.public_search_enums(
            ds_id, filters.str("keyword"), filters.int("limit", 50) or 50
        )
    )


@router.get("/enums/field", summary="字段 → 枚举值")
def field_enums(request: Request):
    filters = QueryFilters(
        request,
        {
            "table_name": ("tableName", "table_name"),
            "column_name": ("columnName", "column_name"),
            "ds_id": ("dsId", "ds_id"),
        },
    )
    table_name = filters.str("table_name")
    column_name = filters.str("column_name")
    if not table_name or not column_name:
        raise BizError("tableName 和 columnName 不能为空")
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(dict_service.public_field_enums(ds_id, table_name, column_name))


@router.get("/enums/types", summary="代码类型汇总（前台浏览）")
def enum_types(request: Request):
    filters = QueryFilters(request, {"ds_id": ("dsId", "ds_id")})
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(dict_service.public_enum_types(ds_id))


@router.get("/orgs/tree", summary="组织树（树形浏览，一次拿全）")
def org_tree(request: Request):
    filters = QueryFilters(
        request,
        {"keyword": ("keyword",), "ds_id": ("dsId", "ds_id")},
    )
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(dict_service.public_org_tree(ds_id, filters.str("keyword")))


@router.get("/orgs", summary="组织速查（只返回启用单位）")
def list_orgs(request: Request):
    filters = QueryFilters(
        request,
        {
            "keyword": ("keyword",),
            "page": ("page",),
            "size": ("size",),
            "ds_id": ("dsId", "ds_id"),
        },
    )
    ds_id = ensure_ds_id(filters.int("ds_id"))
    return api_success(
        dict_service.public_orgs(
            ds_id,
            filters.str("keyword"),
            filters.int("page", 1) or 1,
            filters.int("size", 20) or 20,
        )
    )
