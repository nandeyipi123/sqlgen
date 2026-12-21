"""认证接口测试（登录、错密码、管理员登录、退出登录）。"""


def _login(client, password: str, operator_name: str = "张三"):
    return client.post(
        "/api/auth/login",
        json={"password": password, "operatorName": operator_name},
    )


def test_login_wrong_password_returns_code_400(client):
    """密码错误：HTTP 200 + code=400 + 中文提示。"""
    response = _login(client, "错误密码")
    assert response.status_code == 200

    body = response.json()
    assert body["code"] == 400
    assert body["msg"] == "密码错误，请重新输入"


def test_login_success_returns_token(client):
    """正确密码登录成功，拿到 token 与过期时间。"""
    response = _login(client, "sqlgen@2026", "李四")
    assert response.status_code == 200

    body = response.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["token"]
    assert data["operatorName"] == "李四"
    assert data["role"] == "USER"
    assert len(data["expireAt"]) == 19  # yyyy-MM-dd HH:mm:ss


def test_login_missing_name_returns_code_400(client):
    """姓名为空：code=400。"""
    response = _login(client, "sqlgen@2026", "   ")
    assert response.json()["code"] == 400


def test_logout_revokes_token(client):
    """退出后同一个 token 再访问受保护接口返回 401。"""
    token = _login(client, "sqlgen@2026", "王五").json()["data"]["token"]
    headers = {"Authorization": f"Bearer {token}"}

    first = client.post("/api/auth/logout", headers=headers)
    assert first.json()["code"] == 0

    second = client.post("/api/auth/logout", headers=headers)
    assert second.status_code == 401
    assert second.json()["code"] == 401


def test_protected_endpoint_without_token_returns_401(client):
    """不带头访问受保护接口：HTTP 401 + code=401。"""
    response = client.post("/api/auth/logout")
    assert response.status_code == 401
    assert response.json()["code"] == 401


def test_admin_login(client):
    """管理员密码登录：错密码 code=400，正确密码拿到 adminToken。"""
    wrong = client.post("/api/auth/admin-login", json={"password": "错的"})
    assert wrong.json()["code"] == 400

    ok = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = ok.json()
    assert body["code"] == 0
    assert body["data"]["adminToken"]
    assert len(body["data"]["expireAt"]) == 19


def test_admin_token_ttl_is_ten_hours(client):
    """管理员 token 有效期 = 10 小时（用户反馈 1 小时太短，后台审核时反复被踢回登录页）。"""
    from datetime import datetime

    from app.core.time_utils import now_shanghai

    ok = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    assert ok.json()["code"] == 0
    expire_at = datetime.strptime(ok.json()["data"]["expireAt"], "%Y-%m-%d %H:%M:%S")
    remaining_hours = (expire_at - now_shanghai()).total_seconds() / 3600
    assert 9.9 <= remaining_hours <= 10.1, f"管理员 token 有效期应为 10 小时，实际 {remaining_hours:.2f} 小时"
