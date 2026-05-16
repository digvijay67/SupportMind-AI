import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.analytics import WebhookConfig
from app.schemas.webhook import WebhookRegisterRequest, WebhookConfigOut, WebhookTriggerRequest
from app.services.webhook import dispatch_webhook
import structlog

log = structlog.get_logger()
router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])
ORG_ID = "default"


@router.post("/register", response_model=WebhookConfigOut, status_code=201)
async def register_webhook(
    req: WebhookRegisterRequest, db: AsyncSession = Depends(get_db)
):
    wh = WebhookConfig(
        id=str(uuid.uuid4()),
        org_id=ORG_ID,
        url=str(req.url),
        events=",".join(req.events),
        active=True,
    )
    db.add(wh)
    await db.commit()
    await db.refresh(wh)
    log.info("webhook_registered", url=wh.url, events=wh.events)
    return wh


@router.get("", response_model=list[WebhookConfigOut])
async def list_webhooks(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(WebhookConfig).where(WebhookConfig.org_id == ORG_ID)
    )
    return result.scalars().all()


@router.delete("/{webhook_id}", status_code=204)
async def delete_webhook(webhook_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(WebhookConfig).where(WebhookConfig.id == webhook_id))
    wh = result.scalar_one_or_none()
    if not wh:
        raise HTTPException(404, "Webhook not found")
    await db.delete(wh)
    await db.commit()


@router.post("/trigger")
async def trigger_webhook(
    req: WebhookTriggerRequest, db: AsyncSession = Depends(get_db)
):
    results = await dispatch_webhook(ORG_ID, req.event_type, req.payload, db)
    return {"dispatched": len(results), "results": results}
