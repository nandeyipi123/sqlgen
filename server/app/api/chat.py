"""问答接口（docs/04 §3）：SSE 流式生成 + 会话管理 + 手动验证。"""

import logging
import re

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import Field
from sqlalchemy import delete, func, select

from app.api.query_utils import QueryFilters, ensure_ds_id
from app.core.db import PlatformSession
from app.core.errors import BizError
from app.core.response import api_success
from app.core.schemas import CamelModel
from app.core.security import TokenInfo, require_user
from app.core.time_utils import format_dt
from app.models import ChatMessage, ChatSession
from app.services import example_admin, orchestrator, review_service
from app.services.exec_verifier import explain, verify
from app.services.schema_context import schema_context
from app.services.sql_format import pretty_sql

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["问答生成"])


class ChatRequest(CamelModel):
    """一次提问。sessionId 为空表示新建会话；knowledgeBaseId 为空用默认知识库。"""

    session_id: int | None = None
    knowledge_base_id: int | None = None
    question: str = ""


class SaveExampleRequest(CamelModel):
    """把一条问答存为范例的入参（都可选，不传用消息里的内容）。"""

    question: str | None = None
    domain: str | None = None


class ReviewSubmitRequest(CamelModel):
    """前台提交问题审查（待审查 / 待优化）。"""

    user_note: str = ""
    issue_types: list[str] = Field(default_factory=list)


# ---------- 消息序列化 ----------
def _message_to_dict(message: ChatMessage, review_info: dict | None = None) -> dict:
    """把消息表转成接口 JSON（小驼峰）。"""
    data = {
        "id": message.id,
        "role": message.role,
        "question": message.question,
        "createdAt": format_dt(message.created_at),
    }
    if message.role != "ASSISTANT":
        return data
    data.update(
        {
            "sql": message.sql_text or "",
            # 展示用格式化文本；原文 sql 不动（复制/SQL 展示以原文为准）
            "sqlPretty": pretty_sql(message.sql_text or ""),
            "explain": message.explain or "",
            "assumptions": message.assumptions or [],
            "tables": message.tables_used or [],
            "confidence": float(message.confidence) if message.confidence is not None else None,
            "execStatus": message.exec_status,
            "execError": message.exec_error,
            "rowCount": message.row_count,
            # 历史消息没有单独存"是否截断"标记，按 rowCount=2000 近似（契约只在实时 result 里要求精确）
            "rowCountCapped": bool(message.row_count is not None and message.row_count >= 2000),
            "columns": message.columns_json or [],
            "rows": message.rows_preview or [],
            "repairRounds": message.repair_rounds or 0,
            "elapsedMs": message.elapsed_ms,
            "reviewStatus": review_info["status"] if review_info else None,
            "reviewNote": review_info["userNote"] if review_info else None,
            "reviewIssueTypes": review_info["issueTypes"] if review_info else [],
        }
    )
    return data


# ---------- SSE ----------
def _iter_sse(events):
    """把事件生成器转成 SSE 字节流（data 由 SseEvent 保证是单行 JSON）。"""
    for event in events:
        yield event.to_sse().encode("utf-8")


# 结构化提问软校验（M15）：只记 warning，不阻断（评测脚本/历史用法必须继续可用）
_ORG_NO_PATTERN = re.compile(r"组织编号[为是:：]?\s*[0-9]{4,12}")
_COLUMN_LIST_PATTERN = re.compile(r"(包括列?|包含列?|需要的?列|输出列|显示列)[为是]?[：:]")


def _question_format_warnings(question: str) -> list[str]:
    """返回问题中缺失的结构化要素（组织编号 / 列清单）。"""
    missing: list[str] = []
    if not _ORG_NO_PATTERN.search(question or ""):
        missing.append("组织编号（如：组织编号 5100150）")
    if not _COLUMN_LIST_PATTERN.search(question or ""):
        missing.append("列清单（如：包括：户号、户名、欠费金额）")
    return missing


@router.post("/messages", summary="提问并流式生成 SQL")
def create_message(request: ChatRequest, user: TokenInfo = Depends(require_user)):
    """流式返回阶段进度与最终结果（event: stage / result / error）。

    知识库绑定规则（docs/17 §4.1）：
    - 新会话：用请求里的 knowledgeBaseId，未传用默认知识库
    - 追问：沿用会话的 ds_id，不允许中途换库（传了别的库会 400）
    """
    question = (request.question or "").strip()
    if not question:
        raise BizError("问题不能为空")
    if len(question) > orchestrator.MAX_QUESTION_LENGTH:
        raise BizError(f"问题描述请控制在 {orchestrator.MAX_QUESTION_LENGTH} 字以内")

    missing_parts = _question_format_warnings(question)
    if missing_parts:
        logger.warning(
            "结构化提问缺失：%s（问题：%s）",
            "、".join(missing_parts),
            question[:100],
        )

    ds_id = request.knowledge_base_id
    if request.session_id is not None:
        with PlatformSession() as db:
            session = db.get(ChatSession, request.session_id)
            if session is None or session.operator_name != user.name:
                raise BizError("会话不存在或已删除，请新建会话")
            if ds_id is not None and ds_id != session.ds_id:
                raise BizError("追问不能切换知识库，请新建会话")
            ds_id = session.ds_id
    elif ds_id is not None:
        snapshot = schema_context.get_snapshot(ds_id)
        if snapshot is None or not snapshot.enabled:
            raise BizError("知识库不存在或未启用")
    else:
        ds_id = schema_context.default_ds_id()

    events = orchestrator.run(request.session_id, question, user.name, ds_id=ds_id)
    return StreamingResponse(
        _iter_sse(events),
        media_type="text/event-stream; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            # 关闭 Nginx 等反向代理的缓冲，保证阶段事件实时到达
            "X-Accel-Buffering": "no",
        },
    )


# ---------- 会话 ----------
@router.get("/sessions", summary="我的会话列表")
def list_sessions(request: Request, user: TokenInfo = Depends(require_user)):
    """按使用人过滤，按更新时间倒序分页；只查指定知识库（不传=默认库）。"""
    filters = QueryFilters(
        request,
        {
            "page": ("page",),
            "size": ("size",),
            "knowledge_base_id": ("knowledgeBaseId", "knowledge_base_id", "dsId", "ds_id"),
        },
    )
    page = max(filters.int("page", 1) or 1, 1)
    size = min(max(filters.int("size", 10) or 10, 1), 50)
    ds_id = ensure_ds_id(filters.int("knowledge_base_id"))
    with PlatformSession() as db:
        total = db.execute(
            select(func.count(ChatSession.id)).where(
                ChatSession.operator_name == user.name, ChatSession.ds_id == ds_id
            )
        ).scalar_one()
        rows = db.scalars(
            select(ChatSession)
            .where(ChatSession.operator_name == user.name, ChatSession.ds_id == ds_id)
            .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
            .offset((page - 1) * size)
            .limit(size)
        ).all()
        items = [
            {
                "id": row.id,
                "knowledgeBaseId": row.ds_id,
                "title": row.title,
                "updatedAt": format_dt(row.updated_at),
                "messageCount": row.message_count,
            }
            for row in rows
        ]
    return api_success({"list": items, "total": int(total), "page": page, "size": size})


@router.get("/sessions/{session_id}/messages", summary="会话全部消息")
def list_messages(session_id: int, user: TokenInfo = Depends(require_user)):
    """返回会话里 USER 与 ASSISTANT 两种消息（按时间正序）。"""
    with PlatformSession() as db:
        session = db.get(ChatSession, session_id)
        if session is None or session.operator_name != user.name:
            raise BizError("会话不存在或已删除")
        rows = db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.id)
        ).all()
        review_map = review_service.get_review_map_by_messages(
            [row.id for row in rows if row.role == "ASSISTANT"]
        )
        items = [_message_to_dict(row, review_map.get(row.id)) for row in rows]
    return api_success({"list": items, "total": len(items)})


@router.delete("/sessions/{session_id}", summary="删除会话")
def delete_session(session_id: int, user: TokenInfo = Depends(require_user)):
    """删除会话及其全部消息。"""
    with PlatformSession() as db:
        session = db.get(ChatSession, session_id)
        if session is None or session.operator_name != user.name:
            raise BizError("会话不存在或已删除")
        db.execute(delete(ChatMessage).where(ChatMessage.session_id == session_id))
        db.delete(session)
        db.commit()
    return api_success(None)


# ---------- 问题审查（待审查 / 待优化） ----------
@router.post("/messages/{message_id}/review", summary="提交问题审查")
def submit_review(
    message_id: int,
    request: ReviewSubmitRequest,
    user: TokenInfo = Depends(require_user),
):
    """给助手回答打上待审查/待优化标记（必须写清 userNote）。"""
    return api_success(
        review_service.submit_review(
            message_id,
            request.user_note,
            request.issue_types,
            user.name,
            require_owner=True,
        )
    )


# ---------- 手动验证（MANUAL 档位） ----------
@router.post("/messages/{message_id}/verify", summary="手动试跑验证")
def verify_message(message_id: int, user: TokenInfo = Depends(require_user)):
    """MANUAL 档位下，用户点【验证一下】时调用。

    M33 P0 修复：
    - 按消息所属会话的知识库（ds_id）取档位并传给验证器（此前漏传 → 多库时误用默认业务库）；
    - 库级档位为 SCHEMA（结构库，只 EXPLAIN）时走 `explain` → 成功记 `SCHEMA_OK`，不返回数据；
    - 其余档位仍走 `verify`（真实试跑）→ 成功记 `OK`。
    """
    with PlatformSession() as db:
        message = db.get(ChatMessage, message_id)
        if message is None or message.operator_name != user.name:
            raise BizError("消息不存在")
        if message.role != "ASSISTANT":
            raise BizError("只能验证助手消息")
        if message.exec_status == "SKIPPED":
            # 契约 §6.6：OFF 档位下不要调用，调了返回 400
            raise BizError("当前为 OFF 档位（只生成不验证），不能手动试跑")
        if message.exec_status != "UNVERIFIED":
            raise BizError("当前消息不是待验证状态，无需重复验证")
        sql = message.sql_text or ""
        # 归属知识库跟随会话（与生成时一致；消息本身不存 ds_id）
        session = db.get(ChatSession, message.session_id) if message.session_id else None
        ds_id = session.ds_id if session is not None else None
    if not sql:
        raise BizError("该消息没有可执行的 SQL")

    # 库级档位优先（SCHEMA=结构库 EXPLAIN；AUTO/MANUAL/OFF 走真实试跑逻辑）
    mode = orchestrator._exec_mode(ds_id)
    if mode == "SCHEMA":
        result = explain(sql, ds_id=ds_id)
        exec_status = "SCHEMA_OK" if result.ok else "ERROR"
    else:
        result = verify(sql, ds_id=ds_id)
        exec_status = "OK" if result.ok else "ERROR"
    # 只有真实试跑成功（OK）才落行数/数据预览；SCHEMA_OK 不返回数据
    store_data = result.ok and exec_status == "OK"

    with PlatformSession() as db:
        message = db.get(ChatMessage, message_id)
        if message is not None:
            message.exec_status = exec_status
            message.exec_error = result.error
            message.row_count = result.row_count if store_data else None
            message.columns_json = (result.columns or None) if store_data else None
            message.rows_preview = (result.rows or None) if store_data else None
            db.commit()

    return api_success(
        {
            "execStatus": exec_status,
            "rowCount": result.row_count if store_data else None,
            "rowCountCapped": bool(store_data and result.row_count_capped),
            "columns": result.columns if store_data else [],
            "rows": result.rows if store_data else [],
            "execError": result.error,
        }
    )


# ---------- 存为范例（越用越准的闭环） ----------
@router.post("/messages/{message_id}/save-example", summary="把问答存为范例")
def save_example(
    message_id: int,
    request: SaveExampleRequest,
    user: TokenInfo = Depends(require_user),
):
    """把助手消息的 SQL 存进范例库（source=GENERATED，execStatus=OK 记为已验证）。

    - question 默认取对应 USER 问题原文，可用请求体覆盖
    - domain 不传默认"其他"
    - 同一消息重复保存是幂等的（返回已存在的 exampleId）
    """
    return api_success(
        example_admin.save_from_message(
            message_id=message_id,
            operator=user.name,
            question_override=request.question,
            domain=request.domain,
        )
    )
