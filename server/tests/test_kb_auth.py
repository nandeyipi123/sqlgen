"""M31：/api/knowledge-bases 同时接受 userToken / adminToken。"""


def _user_headers(client, operator="M31测试员"):
    response = client.post(
        "/api/auth/login", json={"password": "sqlgen@2026", "operatorName": operator}
    )
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def test_knowledge_bases_with_user_token(client):
    response = client.get("/api/knowledge-bases", headers=_user_headers(client))
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert isinstance(body["data"], list) and body["data"]
    assert {"id", "name", "displayName"} <= set(body["data"][0])


def test_knowledge_bases_with_admin_token_only(client):
    """管理端只登管理员（无 userToken）时也必须能读知识库列表。"""
    response = client.get("/api/knowledge-bases", headers=_admin_headers(client))
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert isinstance(body["data"], list) and body["data"]


def test_knowledge_bases_without_or_invalid_token(client):
    no_token = client.get("/api/knowledge-bases")
    assert no_token.status_code == 401

    bad_token = client.get(
        "/api/knowledge-bases", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert bad_token.status_code == 401
