"""鉴权：bcrypt 密码校验 + 进程内 token 存储 + FastAPI 依赖。

设计说明（M1，十几人规模）：
- 共享登录密码存在 t_app_config（bcrypt 哈希），登录时填姓名作为身份标识
- token 放进程内 dict，不落库：服务重启后需要重新登录，一期可接受
- 普通用户 token 12 小时，管理员 token 10 小时（见 .env 可调）
"""

import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta

import bcrypt
from fastapi import Header

from app.core.config import settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.time_utils import now_shanghai

ROLE_USER = "USER"
ROLE_ADMIN = "ADMIN"


@dataclass
class TokenInfo:
    """一个已登录身份的完整信息。"""

    token: str
    name: str
    role: str
    expire_at: datetime


# 进程内 token 表：token 字符串 -> 登录信息
_tokens: dict[str, TokenInfo] = {}
_tokens_lock = threading.Lock()


# ---------- 密码 ----------
def hash_password(plain: str) -> str:
    """生成 bcrypt 哈希（种子迁移、改密码时用）。"""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """校验明文密码与 bcrypt 哈希是否匹配。"""
    if not plain or not hashed:
        return False
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        # 哈希格式不合法（比如种子写错），当作校验失败
        return False


# ---------- token ----------
def _purge_expired_tokens() -> None:
    """清掉已过期的 token（登录时顺带做，防止字典越积越大）。"""
    current = now_shanghai()
    expired = [token for token, info in _tokens.items() if info.expire_at <= current]
    for token in expired:
        _tokens.pop(token, None)


def _create_token(name: str, role: str, ttl_hours: int) -> TokenInfo:
    """生成新 token 并登记到进程内字典。"""
    info = TokenInfo(
        token=secrets.token_urlsafe(32),
        name=name,
        role=role,
        expire_at=now_shanghai() + timedelta(hours=ttl_hours),
    )
    with _tokens_lock:
        if _tokens:
            _purge_expired_tokens()
        _tokens[info.token] = info
    return info


def create_user_token(operator_name: str) -> TokenInfo:
    """登录成功后签发普通用户 token（默认 12 小时）。"""
    return _create_token(operator_name, ROLE_USER, settings.user_token_ttl_hours)


def create_admin_token() -> TokenInfo:
    """管理员密码校验通过后签发管理员 token（默认 10 小时）。"""
    return _create_token("管理员", ROLE_ADMIN, settings.admin_token_ttl_hours)


def revoke_token(token: str) -> None:
    """注销一个 token（退出登录）。"""
    with _tokens_lock:
        _tokens.pop(token, None)


def get_token_info(token: str) -> TokenInfo | None:
    """查 token；已过期的顺手清掉。"""
    with _tokens_lock:
        info = _tokens.get(token)
        if info is not None and info.expire_at <= now_shanghai():
            _tokens.pop(token, None)
            info = None
    return info


def _extract_bearer(authorization: str | None) -> str:
    """从请求头 Authorization: Bearer xxx 里取出 token。"""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedError()
    token = authorization[7:].strip()
    if not token:
        raise UnauthorizedError()
    return token


# ---------- FastAPI 依赖 ----------
def require_any_token(authorization: str | None = Header(default=None, description="Bearer <token>")) -> TokenInfo:
    """只要 token 有效即可（退出登录用）。"""
    info = get_token_info(_extract_bearer(authorization))
    if info is None:
        raise UnauthorizedError()
    return info


def require_user(authorization: str | None = Header(default=None, description="Bearer <userToken>")) -> TokenInfo:
    """普通接口依赖：必须是普通用户 token。"""
    info = get_token_info(_extract_bearer(authorization))
    if info is None:
        raise UnauthorizedError()
    if info.role != ROLE_USER:
        raise UnauthorizedError("请使用普通用户 token 访问该接口")
    return info


def require_admin(authorization: str | None = Header(default=None, description="Bearer <adminToken>")) -> TokenInfo:
    """管理端接口依赖：必须是管理员 token。"""
    info = get_token_info(_extract_bearer(authorization))
    if info is None:
        raise UnauthorizedError()
    if info.role != ROLE_ADMIN:
        raise ForbiddenError()
    return info
