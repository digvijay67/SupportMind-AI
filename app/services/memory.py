import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.conversation import Conversation, Message, MessageRole
from app.redis_client import cache_get, cache_set, cache_delete
from app.config import settings
import structlog

log = structlog.get_logger()
MEMORY_KEY = "conv:{session_id}:history"


async def get_or_create_conversation(
    session_id: str, org_id: str, db: AsyncSession
) -> Conversation:
    result = await db.execute(
        select(Conversation).where(Conversation.session_id == session_id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        conv = Conversation(session_id=session_id, org_id=org_id)
        db.add(conv)
        await db.flush()
        log.info("conversation_created", session_id=session_id)
    return conv


async def get_history(session_id: str, db: AsyncSession, limit: int = 10) -> list[dict]:
    key = MEMORY_KEY.format(session_id=session_id)
    cached = await cache_get(key)
    if cached:
        return json.loads(cached)

    result = await db.execute(
        select(Message)
        .join(Conversation)
        .where(Conversation.session_id == session_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
    )
    messages = list(reversed(result.scalars().all()))
    history = [{"role": m.role.value, "content": m.content} for m in messages]

    await cache_set(key, json.dumps(history), ttl=settings.memory_ttl)
    return history


async def save_message(
    session_id: str,
    role: MessageRole,
    content: str,
    sources: list | None,
    db: AsyncSession,
) -> None:
    result = await db.execute(
        select(Conversation).where(Conversation.session_id == session_id)
    )
    conv = result.scalar_one()
    msg = Message(
        conversation_id=conv.id,
        role=role,
        content=content,
        sources=json.dumps(sources) if sources else None,
    )
    db.add(msg)
    key = MEMORY_KEY.format(session_id=session_id)
    await cache_delete(key)
