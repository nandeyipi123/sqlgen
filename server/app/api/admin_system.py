"""管理端：系统配置 / 提示词 / 统计 / 日志（docs/04 §5.6）。"""

from fastapi import APIRouter, Depends, Request

from app.api.query_utils import QueryFilters, ensure_ds_id
from app.core.response import api_success
from app.core.schemas import CamelModel
from app.core.security import require_admin
from app.services import system_service

router = APIRouter(prefix="/admin", tags=["管理端-系统"], dependencies=[Depends(require_admin)])


class ConfigUpdate(CamelModel):
    """只允许改这三项；apiKey 只读。"""

    exec_verify_mode: str | None = None
    daily_token_budget: int | None = None
    llm_model: str | None = None


class PromptUpdate(CamelModel):
    content: str = ""


@router.get("/config", summary="读取系统配置")
def get_config():
    return api_success(system_service.get_config())


@router.put("/config", summary="修改系统配置")
def update_config(request: ConfigUpdate):
    return api_success(
        system_service.update_config(
            exec_verify_mode=request.exec_verify_mode,
            daily_token_budget=request.daily_token_budget,
            llm_model=request.llm_model,
        )
    )


@router.get("/prompts", summary="提示词列表")
def list_prompts():
    return api_success(system_service.list_prompts())


@router.put("/prompts/{code}", summary="修改提示词")
def update_prompt(code: str, request: PromptUpdate):
    return api_success(system_service.update_prompt(code, request.content))


@router.get("/stats", summary="统计卡片（按知识库）")
def get_stats(request: Request):
    filters = QueryFilters(request, {"ds_id": ("dsId", "ds_id")})
    return api_success(system_service.get_stats(ensure_ds_id(filters.int("ds_id"))))


@router.get("/logs/llm", summary="LLM 调用日志（可按知识库）")
def list_llm_logs(request: Request):
    filters = QueryFilters(
        request,
        {
            "page": ("page",),
            "size": ("size",),
            "date": ("date",),
            "ds_id": ("dsId", "ds_id"),
        },
    )
    ds_id = filters.int("ds_id")
    if ds_id is not None:
        ds_id = ensure_ds_id(ds_id)  # 传了才校验/过滤；不传保持全局
    return api_success(
        system_service.list_llm_logs(
            filters.int("page", 1) or 1,
            filters.int("size", 20) or 20,
            filters.str("date"),
            ds_id,
        )
    )


@router.get("/logs/chat", summary="问答日志（按知识库）")
def list_chat_logs(request: Request):
    filters = QueryFilters(
        request,
        {
            "page": ("page",),
            "size": ("size",),
            "exec_status": ("execStatus", "exec_status"),
            "ds_id": ("dsId", "ds_id"),
            "message_id": ("messageId", "message_id"),
            "operator_name": ("operatorName", "operator_name"),
            "date_from": ("dateFrom", "date_from"),
            "date_to": ("dateTo", "date_to"),
            "keyword": ("keyword",),
        },
    )
    return api_success(
        system_service.list_chat_logs(
            filters.int("page", 1) or 1,
            filters.int("size", 20) or 20,
            filters.str("exec_status"),
            ensure_ds_id(filters.int("ds_id")),
            message_id=filters.int("message_id"),
            operator_name=filters.str("operator_name"),
            date_from=filters.str("date_from"),
            date_to=filters.str("date_to"),
            keyword=filters.str("keyword"),
        )
    )
