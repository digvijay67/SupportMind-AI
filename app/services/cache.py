import hashlib
import json
from app.redis_client import cache_get, cache_set, cache_delete
from app.config import settings
import structlog

log = structlog.get_logger()


def make_cache_key(query: str, org_id: str) -> str:
    raw = f"{org_id}:{query}"
    return "rag:" + hashlib.sha256(raw.encode()).hexdigest()


async def get_cached_response(query: str, org_id: str) -> dict | None:
    key = make_cache_key(query, org_id)
    val = await cache_get(key)
    if val:
        log.debug("cache_hit", query=query[:50])
        return json.loads(val)
    return None


async def set_cached_response(query: str, org_id: str, response: dict) -> None:
    key = make_cache_key(query, org_id)
    await cache_set(key, json.dumps(response), ttl=settings.cache_ttl)


async def invalidate_org_cache(org_id: str) -> None:
    log.info("cache_invalidated", org_id=org_id)
