import asyncio
import redis.asyncio as redis
from app.config import settings
import structlog

log = structlog.get_logger()
_pools: dict[int, redis.ConnectionPool] = {}


async def get_redis() -> redis.Redis:
    loop_id = id(asyncio.get_running_loop())
    if loop_id not in _pools:
        _pools[loop_id] = redis.ConnectionPool.from_url(
            settings.redis_url, decode_responses=True
        )
    return redis.Redis(connection_pool=_pools[loop_id])


async def cache_get(key: str) -> str | None:
    r = await get_redis()
    val = await r.get(key)
    log.debug("cache_get", key=key, hit=val is not None)
    return val


async def cache_set(key: str, value: str, ttl: int = 3600) -> None:
    r = await get_redis()
    await r.setex(key, ttl, value)
    log.debug("cache_set", key=key, ttl=ttl)


async def cache_delete(key: str) -> None:
    r = await get_redis()
    await r.delete(key)


async def ping_redis() -> bool:
    try:
        r = await get_redis()
        return await r.ping()
    except Exception:
        return False
