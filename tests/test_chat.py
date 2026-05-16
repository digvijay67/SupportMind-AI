import pytest
from unittest.mock import patch, AsyncMock


RAG_RESULT = {
    "answer": "Our refund policy allows returns within 30 days.",
    "sources": [{"content": "Refunds are accepted within 30 days.", "document_id": "doc-1"}],
    "response_time_ms": 250,
    "cache_hit": False,
}


@pytest.mark.asyncio
async def test_chat_basic(client):
    with (
        patch("app.routes.chat.query_rag", new_callable=AsyncMock, return_value=RAG_RESULT),
        patch("app.routes.chat.log_query", new_callable=AsyncMock),
        patch("app.routes.chat.deliver_webhook") as mock_wh,
    ):
        mock_wh.delay = lambda *a, **kw: None
        response = await client.post(
            "/api/v1/chat",
            json={"message": "What is the refund policy?", "session_id": "test-session-1"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["answer"] == RAG_RESULT["answer"]
        assert data["session_id"] == "test-session-1"
        assert data["cache_hit"] is False
        assert isinstance(data["sources"], list)


@pytest.mark.asyncio
async def test_chat_creates_conversation(client):
    with (
        patch("app.routes.chat.query_rag", new_callable=AsyncMock, return_value=RAG_RESULT),
        patch("app.routes.chat.log_query", new_callable=AsyncMock),
        patch("app.routes.chat.deliver_webhook") as mock_wh,
    ):
        mock_wh.delay = lambda *a, **kw: None
        session_id = "new-session-xyz"
        response = await client.post(
            "/api/v1/chat",
            json={"message": "Hello", "session_id": session_id},
        )
        assert response.status_code == 200

        conv_response = await client.get("/api/v1/chat/conversations")
        assert conv_response.status_code == 200
        sessions = [c["session_id"] for c in conv_response.json()]
        assert session_id in sessions


@pytest.mark.asyncio
async def test_list_conversations(client):
    response = await client.get("/api/v1/chat/conversations")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_delete_conversation_not_found(client):
    response = await client.delete("/api/v1/chat/conversations/nonexistent")
    assert response.status_code == 404
