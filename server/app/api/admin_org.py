"""管理端：组织字典（t_org_dict）查看/编辑（M9）。

组织树数据由 Lead/迁移脚本导入；本接口只负责查看与人工修正单位名/简称/启用状态。
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, or_, select

from app.api.query_utils import QueryFilters
from app.core.db import PlatformSession
from app.core.errors import BizError
from app.core.response import api_success
from app.core.schemas import CamelModel
from app.core.security import require_admin
from app.models import OrgDict

router = APIRouter(prefix="/admin", tags=["管理端-组织"])


class OrgUpdate(CamelModel):
    org_name: str | None = None
    short_name: str | None = None
    enabled: bool | None = None


def _to_dict(row: OrgDict) -> dict:
    return {
        "id": row.id,
        "dsId": row.ds_id,
        "orgNo": row.org_no,
        "orgName": row.org_name,
        "shortName": row.short_name,
        "level": row.level,
        "parentNo": row.parent_no,
        "idPath": row.id_path,
        "namePath": row.name_path,
        "enabled": bool(row.enabled),
    }


@router.get("/orgs", summary="组织字典列表")
def list_orgs(request: Request, _admin=Depends(require_admin)):
    filters = QueryFilters(
        request,
        {
            "ds_id": ("dsId", "ds_id"),
            "keyword": ("keyword",),
            "page": ("page",),
            "size": ("size",),
        },
    )
    ds_id = filters.int("ds_id")
    keyword = filters.str("keyword")
    page = max(filters.int("page", 1) or 1, 1)
    size = min(max(filters.int("size", 20) or 20, 1), 200)
    with PlatformSession() as db:
        stmt = select(OrgDict)
        if ds_id is not None:
            stmt = stmt.where(OrgDict.ds_id == ds_id)
        if keyword:
            like = f"%{keyword.strip()}%"
            stmt = stmt.where(
                or_(OrgDict.org_name.like(like), OrgDict.short_name.like(like), OrgDict.org_no.like(like))
            )
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = db.scalars(
            stmt.order_by(OrgDict.level, OrgDict.org_no)
            .offset((page - 1) * size)
            .limit(size)
        ).all()
        items = [_to_dict(row) for row in rows]
    return api_success({"list": items, "total": int(total), "page": page, "size": size})


@router.put("/orgs/{org_id}", summary="修改组织单位名称/简称/启用状态")
def update_org(org_id: int, request: OrgUpdate, _admin=Depends(require_admin)):
    with PlatformSession() as db:
        row = db.get(OrgDict, org_id)
        if row is None:
            raise BizError("组织单位不存在")
        if request.org_name is not None:
            if not request.org_name.strip():
                raise BizError("单位名称不能为空")
            row.org_name = request.org_name.strip()
        if request.short_name is not None:
            # 语义与字段字典一致：null/不传 = 不更新；""（空串）= 清空简称
            row.short_name = request.short_name.strip() or None
        if request.enabled is not None:
            row.enabled = 1 if request.enabled else 0
        db.commit()
        return api_success(_to_dict(row))
