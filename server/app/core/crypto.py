"""敏感信息加密：数据源密码用 Fernet 对称加密后存库（M3）。

密钥来自 .env 的 APP_SECRET_KEY（同一个密钥才能解开）。
Fernet 密钥要求是 32 字节的 urlsafe base64，这里用 SHA-256(APP_SECRET_KEY) 派生，
所以 APP_SECRET_KEY 可以是任意长度字符串。
"""

import base64
import hashlib
import logging

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

logger = logging.getLogger(__name__)

MASK = "****"


def _fernet() -> Fernet:
    """由 APP_SECRET_KEY 派生 Fernet 实例。"""
    digest = hashlib.sha256(settings.app_secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plain: str) -> str:
    """加密明文；空字符串返回空字符串（表示未设置密码）。"""
    if not plain:
        return ""
    return _fernet().encrypt(plain.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str) -> str:
    """解密。解不开时按"历史明文"处理并告警（兼容 M1 时代的明文占位）。"""
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        logger.warning("数据源密码解密失败（APP_SECRET_KEY 可能改过），按明文处理")
        return token


def mask_secret() -> str:
    """接口返回密码时的脱敏值。"""
    return MASK
