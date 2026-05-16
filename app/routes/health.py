from fastapi import APIRouter
from app.database import engine
from app.redis_client import ping_redis
from app.vector_store import ping_chroma
from sqlalchemy import text
import structlog

log = structlog.get_logger()
router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    db_ok = False
    redis_ok = False
    chroma_ok = False

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception as e:
        log.warning("health_db_fail", error=str(e))

    try:
        redis_ok = await ping_redis()
    except Exception as e:
        log.warning("health_redis_fail", error=str(e))

    try:
        chroma_ok = await ping_chroma()
    except Exception as e:
        log.warning("health_chroma_fail", error=str(e))

    all_ok = db_ok and redis_ok and chroma_ok
    return {
        "status": "healthy" if all_ok else "degraded",
        "services": {
            "database": "up" if db_ok else "down",
            "redis": "up" if redis_ok else "down",
            "chromadb": "up" if chroma_ok else "down",
        },
    }
