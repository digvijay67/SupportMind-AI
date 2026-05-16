from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.conversation import Conversation, MessageRole
from app.schemas.chat import ChatRequest, ChatResponse, ConversationOut, MessageOut
from app.services.rag import query_rag
from app.services.memory import get_or_create_conversation, get_history, save_message
from app.services.analytics import log_query
from app.tasks.webhook_task import deliver_webhook
import structlog

log = structlog.get_logger()
router = APIRouter(prefix="/api/v1/chat", tags=["chat"])
ORG_ID = "default"


@router.post("", response_model=ChatResponse)
async def chat(req: ChatRequest, db: AsyncSession = Depends(get_db)):
    await get_or_create_conversation(req.session_id, ORG_ID, db)
    history = await get_history(req.session_id, db)

    result = await query_rag(req.message, ORG_ID, history)

    await save_message(req.session_id, MessageRole.user, req.message, None, db)
    await save_message(
        req.session_id, MessageRole.assistant, result["answer"], result["sources"], db
    )
    await db.commit()

    doc_ids = [s.get("document_id") for s in result["sources"] if s.get("document_id")]
    await log_query(
        ORG_ID,
        req.message,
        result["answer"],
        result["response_time_ms"],
        result["cache_hit"],
        db,
        doc_ids,
    )
    await db.commit()

    deliver_webhook.delay(
        ORG_ID, "chat.answered", {"question": req.message, "session_id": req.session_id}
    )

    return ChatResponse(
        answer=result["answer"],
        sources=result["sources"],
        session_id=req.session_id,
        response_time_ms=result["response_time_ms"],
        cache_hit=result["cache_hit"],
    )


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Conversation)
        .where(Conversation.org_id == ORG_ID)
        .order_by(Conversation.updated_at.desc())
    )
    return result.scalars().all()


@router.get("/conversations/{conv_id}/history", response_model=list[MessageOut])
async def get_conversation_history(conv_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Conversation).where(Conversation.id == conv_id))
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(404, "Conversation not found")
    return conv.messages


@router.delete("/conversations/{conv_id}", status_code=204)
async def delete_conversation(conv_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Conversation).where(Conversation.id == conv_id))
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(404, "Conversation not found")
    await db.delete(conv)
    await db.commit()
    log.info("conversation_deleted", conversation_id=conv_id)
