import pytest
from unittest.mock import patch, AsyncMock
import io


@pytest.mark.asyncio
async def test_list_documents_empty(client):
    response = await client.get("/api/v1/documents")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_upload_no_file_or_url(client):
    response = await client.post("/api/v1/documents")
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_upload_pdf(client):
    with (
        patch("app.routes.documents.save_temp_file", return_value="/tmp/test.pdf"),
        patch("app.routes.documents.process_document") as mock_task,
    ):
        mock_task.delay = lambda *a, **kw: None
        pdf_bytes = b"%PDF-1.4 fake pdf content"
        response = await client.post(
            "/api/v1/documents",
            files={"file": ("test.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "test.pdf"
        assert data["source_type"] == "pdf"
        assert data["status"] == "processing"


@pytest.mark.asyncio
async def test_upload_pdf_octet_stream(client):
    with (
        patch("app.routes.documents.save_temp_file", return_value="/tmp/test.pdf"),
        patch("app.routes.documents.process_document") as mock_task,
    ):
        mock_task.delay = lambda *a, **kw: None
        pdf_bytes = b"%PDF-1.4 fake pdf content"
        response = await client.post(
            "/api/v1/documents",
            files={"file": ("test.pdf", io.BytesIO(pdf_bytes), "application/octet-stream")},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "test.pdf"
        assert data["source_type"] == "pdf"
        assert data["status"] == "processing"


@pytest.mark.asyncio
async def test_get_document_not_found(client):
    response = await client.get("/api/v1/documents/nonexistent-id")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_document_not_found(client):
    response = await client.delete("/api/v1/documents/nonexistent-id")
    assert response.status_code == 404
