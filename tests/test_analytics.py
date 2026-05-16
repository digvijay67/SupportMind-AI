import pytest
from unittest.mock import patch, AsyncMock


@pytest.mark.asyncio
async def test_analytics_summary(client):
    mock_summary = {
        "total_queries": 42,
        "avg_response_time_ms": 312.5,
        "total_documents": 5,
        "cache_hit_rate": 28.6,
        "period_days": 7,
    }
    with patch("app.routes.analytics.get_summary", new_callable=AsyncMock, return_value=mock_summary):
        response = await client.get("/api/v1/analytics/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["total_queries"] == 42
        assert data["total_documents"] == 5
        assert "cache_hit_rate" in data


@pytest.mark.asyncio
async def test_analytics_summary_custom_period(client):
    mock_summary = {
        "total_queries": 10,
        "avg_response_time_ms": 200.0,
        "total_documents": 3,
        "cache_hit_rate": 0.0,
        "period_days": 30,
    }
    with patch("app.routes.analytics.get_summary", new_callable=AsyncMock, return_value=mock_summary):
        response = await client.get("/api/v1/analytics/summary?period_days=30")
        assert response.status_code == 200
        assert response.json()["period_days"] == 30


@pytest.mark.asyncio
async def test_top_questions(client):
    from datetime import datetime, timezone
    mock_questions = [
        {"question": "What is your refund policy?", "count": 15, "last_asked": datetime.now(timezone.utc)},
        {"question": "How do I cancel?", "count": 9, "last_asked": datetime.now(timezone.utc)},
    ]
    with patch("app.routes.analytics.get_top_questions", new_callable=AsyncMock, return_value=mock_questions):
        response = await client.get("/api/v1/analytics/top-questions")
        assert response.status_code == 200
        data = response.json()
        assert "questions" in data
        assert len(data["questions"]) == 2
        assert data["questions"][0]["question"] == "What is your refund policy?"


@pytest.mark.asyncio
async def test_top_questions_with_limit(client):
    with patch("app.routes.analytics.get_top_questions", new_callable=AsyncMock, return_value=[]):
        response = await client.get("/api/v1/analytics/top-questions?limit=5&period_days=14")
        assert response.status_code == 200
