"""数据源密码加密测试。"""

from app.core import crypto


def test_encrypt_decrypt_roundtrip():
    plain = "sqlgen_ro_2026!@#"
    token = crypto.encrypt_secret(plain)
    assert token != plain
    assert crypto.decrypt_secret(token) == plain


def test_empty_secret():
    assert crypto.encrypt_secret("") == ""
    assert crypto.decrypt_secret("") == ""


def test_plaintext_fallback_for_legacy_data():
    """老数据是明文时，解密失败要按原文返回（兼容 M1/M2 手灌的数据源）。"""
    assert crypto.decrypt_secret("plain-password") == "plain-password"


def test_mask_secret():
    assert crypto.mask_secret() == "****"
