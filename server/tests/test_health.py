"""健康检查接口测试。"""

from app.core.config import settings


def test_health_returns_contract_fields(client):
    """GET /api/health 返回契约要求的 4 个字段。"""
    response = client.get("/api/health")
    assert response.status_code == 200

    body = response.json()
    assert body["code"] == 0
    assert body["msg"] == "ok"

    data = body["data"]
    assert data["status"] == "UP"
    assert data["version"] == settings.app_version
    # 没有配置 DEEPSEEK_API_KEY 时必须为 false（本机当前就是这种情况）
    assert data["llmConfigured"] == settings.llm_configured
    assert data["execVerifyMode"] in ("AUTO", "SCHEMA", "MANUAL", "OFF")
