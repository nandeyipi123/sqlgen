"""认证接口（docs/04 §2）。

- POST /api/auth/login        共享密码 + 姓名 → 普通用户 token（12 小时）
- POST /api/auth/admin-login  管理员密码 → 管理员 token（10 小时）
- POST /api/auth/logout       退出登录（作废当前 token）
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import BizError
from app.core.response import api_success
from app.core.schemas import CamelModel
from app.core.security import (
    TokenInfo,
    create_admin_token,
    create_user_token,
    require_any_token,
    revoke_token,
    verify_password,
)
from app.core.time_utils import format_dt
from app.models import AppConfig

router = APIRouter(prefix="/auth", tags=["认证"])

# 姓名与密码的长度上限，防止被拿来做奇怪的事情
MAX_NAME_LENGTH = 32
MAX_PASSWORD_LENGTH = 128


class LoginRequest(CamelModel):
    """登录入参：共享密码 + 使用人姓名。"""

    password: str = ""
    operator_name: str = ""


class AdminLoginRequest(CamelModel):
    """管理员登录入参：只有密码。"""

    password: str = ""


class LoginData(CamelModel):
    """登录成功返回。"""

    token: str
    operator_name: str
    role: str
    expire_at: str


class AdminLoginData(CamelModel):
    """管理员登录成功返回。"""

    admin_token: str
    expire_at: str


def _read_password_hash(db: Session, key: str) -> str:
    """从 t_app_config 读密码哈希；没初始化时给出明确提示。"""
    row = db.get(AppConfig, key)
    if row is None or not row.config_value:
        raise BizError(
            "系统尚未初始化，请先执行数据库迁移：uv run alembic upgrade head",
            code=500,
        )
    return row.config_value


@router.post("/login", summary="登录")
def login(request: LoginRequest, db: Session = Depends(get_db)):
    """校验共享密码，签发普通用户 token。"""
    operator_name = request.operator_name.strip()
    if not request.password or not operator_name:
        raise BizError("请输入登录密码和使用人姓名")
    if len(operator_name) > MAX_NAME_LENGTH:
        raise BizError(f"使用人姓名请控制在 {MAX_NAME_LENGTH} 字以内")
    if len(request.password) > MAX_PASSWORD_LENGTH:
        raise BizError("密码过长，请检查输入")

    if not verify_password(request.password, _read_password_hash(db, "login_password")):
        raise BizError("密码错误，请重新输入")

    info = create_user_token(operator_name)
    return api_success(
        LoginData(
            token=info.token,
            operator_name=info.name,
            role=info.role,
            expire_at=format_dt(info.expire_at) or "",
        )
    )


@router.post("/admin-login", summary="管理员登录")
def admin_login(request: AdminLoginRequest, db: Session = Depends(get_db)):
    """校验管理员密码，签发管理员 token。"""
    if not request.password:
        raise BizError("请输入管理员密码")
    if len(request.password) > MAX_PASSWORD_LENGTH:
        raise BizError("密码过长，请检查输入")

    if not verify_password(request.password, _read_password_hash(db, "admin_password")):
        raise BizError("管理员密码错误，请重新输入")

    info = create_admin_token()
    return api_success(AdminLoginData(admin_token=info.token, expire_at=format_dt(info.expire_at) or ""))


@router.post("/logout", summary="退出登录")
def logout(info: TokenInfo = Depends(require_any_token)):
    """作废当前 token。退出后该 token 再访问受保护接口会返回 401。"""
    revoke_token(info.token)
    return api_success(None)
