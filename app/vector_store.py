import asyncio
import chromadb
from chromadb.config import Settings as ChromaSettings
from app.config import settings
import structlog
from typing import Any, Optional

log = structlog.get_logger()
_client: Optional[Any] = None


async def get_chroma_client() -> Any:
    global _client
    if _client is None:
        def create_client():
            return chromadb.Client(
                settings=ChromaSettings(
                    anonymized_telemetry=False,
                    chroma_server_host=settings.chromadb_host,
                    chroma_server_http_port=settings.chromadb_port,
                )
            )

        _client = await asyncio.to_thread(create_client)
    return _client


async def get_collection(org_id: str):
    client = await get_chroma_client()
    name = f"org_{org_id}"
    return await asyncio.to_thread(
        client.get_or_create_collection,
        name=name,
        metadata={"hnsw:space": "cosine"},
    )


async def delete_document_vectors(org_id: str, document_id: str) -> None:
    col = await get_collection(org_id)
    results = await asyncio.to_thread(col.get, where={"document_id": document_id})
    if results["ids"]:
        await asyncio.to_thread(col.delete, ids=results["ids"])
        log.info("vectors_deleted", document_id=document_id, count=len(results["ids"]))


async def ping_chroma() -> bool:
    try:
        client = await get_chroma_client()
        await asyncio.to_thread(client.heartbeat)
        return True
    except Exception:
        return False
