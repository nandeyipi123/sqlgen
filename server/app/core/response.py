"""统一响应工具。

接口约定（docs/04 §1）：
    统一响应体 {"code": 0, "msg": "ok", "data": ...}
"""

from typing import Any

from fastapi.responses import JSONResponse
from pydantic import BaseModel


def _to_jsonable(data: Any) -> Any:
    """把 Pydantic 模型转成可 JSON 序列化的字典（小驼峰）。"""
    if isinstance(data, BaseModel):
        return data.model_dump(by_alias=True)
    return data


def api_response(
    code: int = 0,
    msg: str = "ok",
    data: Any = None,
    http_status: int | None = None,
) -> JSONResponse:
    """构造统一响应体。

    http_status 不传时按接口契约推导：401/403 用同值，其余都用 200。
    """
    if http_status is None:
        http_status = code if code in (401, 403) else 200
    return JSONResponse(
        status_code=http_status,
        content={"code": code, "msg": msg, "data": _to_jsonable(data)},
        media_type="application/json; charset=utf-8",
    )


def api_success(data: Any = None, msg: str = "ok") -> JSONResponse:
    """成功响应（code=0）。"""
    return api_response(code=0, msg=msg, data=data)
