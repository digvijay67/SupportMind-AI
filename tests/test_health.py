import pytest
from unittest.mock import patch


@pytest.mark.asyncio
async def test_health_check(client):
    with (
        patch("app.routes.health.ping_redis", return_value=True),
        patch("app.routes.health.ping_chroma", return_value=True),
    ):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "services" in data
        assert "database" in data["services"]
        assert "redis" in data["services"]
        assert "chromadb" in data["services"]


@pytest.mark.asyncio
async def test_health_degraded(client):
    with (
        patch("app.routes.health.ping_redis", return_value=False),
        patch("app.routes.health.ping_chroma", return_value=False),
    ):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "degraded"
        assert data["services"]["redis"] == "down"
        assert data["services"]["chromadb"] == "down"
