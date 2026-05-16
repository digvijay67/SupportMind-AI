import pytest
from unittest.mock import patch, AsyncMock


@pytest.mark.asyncio
async def test_register_webhook(client):
    response = await client.post(
        "/api/v1/webhooks/register",
        json={"url": "https://example.com/hook", "events": ["document.processed", "chat.answered"]},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["url"] == "https://example.com/hook"
    assert "document.processed" in data["events"]
    assert data["active"] is True


@pytest.mark.asyncio
async def test_list_webhooks(client):
    response = await client.get("/api/v1/webhooks")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_trigger_webhook(client):
    with patch("app.routes.webhooks.dispatch_webhook", new_callable=AsyncMock, return_value=[]):
        response = await client.post(
            "/api/v1/webhooks/trigger",
            json={"event_type": "document.processed", "payload": {"document_id": "abc"}},
        )
        assert response.status_code == 200
        data = response.json()
        assert "dispatched" in data


@pytest.mark.asyncio
async def test_delete_webhook_not_found(client):
    response = await client.delete("/api/v1/webhooks/nonexistent-id")
    assert response.status_code == 404
