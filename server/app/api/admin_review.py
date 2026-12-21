"""管理端：SQL 问题审查（列表 / 统计 / 从问答日志转入 / 处理 / 删除）。"""

from fastapi import APIRouter, Depends, Request
from pydantic import Field

from app.api.query_utils import QueryFilters, ensure_ds_id
from app.core.response import api_success
from app.core.schemas import CamelModel
from app.core.security import require_admin
from app.services import review_service

router = APIRouter(
    prefix="/admin/reviews",
    tags=["管理端-问题审查"],
    dependencies=[Depends(require_admin)],
)


class AdminReviewFromMessageRequest(CamelModel):
    """问答日志消息转入待审查。"""

    message_id: int
    user_note: str = ""
    issue_types: list[str] = Field(default_factory=list)


class AdminReviewUpdateRequest(CamelModel):
    """管理员处理审查记录（可选一键写入范例库）。"""

    status: str | None = None
    resolution_types: list[str] | None = None
    resolution_note: str | None = None
    corrected_sql: str | None = None
    save_to_example: bool = False
    example_question: str | None = None
    example_domain: str | None = None


@router.get("", summary="问题审查列表")
def list_reviews(request: Request):
    filters = QueryFilters(
        request,
        {
            "ds_id": ("dsId", "ds_id"),
            "status": ("status",),
            "issue_type": ("issueType", "issue_type"),
            "keyword": ("keyword",),
            "message_id": ("messageId", "message_id"),
            "page": ("page",),
            "size": ("size",),
        },
    )
    return api_success(
        review_service.list_reviews(
            ds_id=ensure_ds_id(filters.int("ds_id")),
            status=filters.str("status"),
            issue_type=filters.str("issue_type"),
            keyword=filters.str("keyword"),
            page=filters.int("page", 1) or 1,
            size=filters.int("size", 20) or 20,
            message_id=filters.int("message_id"),
        )
    )


@router.get("/summary", summary="问题审查状态计数")
def get_summary(request: Request):
    filters = QueryFilters(request, {"ds_id": ("dsId", "ds_id")})
    return api_success(review_service.get_summary(ensure_ds_id(filters.int("ds_id"))))


@router.post("/from-message", summary="问答日志消息转入待审查")
def from_message(request: AdminReviewFromMessageRequest):
    return api_success(
        review_service.submit_review(
            request.message_id,
            request.user_note,
            request.issue_types,
            "管理员",
            require_owner=False,
        )
    )


@router.put("/{review_id}", summary="处理审查记录")
def update_review(review_id: int, request: AdminReviewUpdateRequest):
    return api_success(
        review_service.update_review(
            review_id,
            status=request.status,
            resolution_types=request.resolution_types,
            resolution_note=request.resolution_note,
            corrected_sql=request.corrected_sql,
            save_to_example=request.save_to_example,
            example_question=request.example_question,
            example_domain=request.example_domain,
        )
    )


@router.delete("/{review_id}", summary="删除审查记录")
def delete_review(review_id: int):
    review_service.delete_review(review_id)
    return api_success(None)
