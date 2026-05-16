import asyncio
import hashlib
import hmac
import json
import time

import httpx
from app.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.config import settings
import structlog

log = structlog.get_logger()


@celery_app.task(bind=True, max_retries=3, name="tasks.deliver_webhook")
def deliver_webhook(self, org_id: str, event_type: str, payload: dict):
    async def _run():
        from app.models.analytics import WebhookConfig
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(WebhookConfig).where(
                    WebhookConfig.org_id == org_id,
                    WebhookConfig.active.is_(True),
                )
            )
            configs = result.scalars().all()

            if not configs:
                return

            body_data = {
                "event": event_type,
                "payload": payload,
                "ts": int(time.time()),
            }
            body = json.dumps(body_data)
            sig = hmac.new(
                settings.webhook_secret.encode(), body.encode(), hashlib.sha256
            ).hexdigest()
            headers = {
                "Content-Type": "application/json",
                "X-SupportMind-Signature": f"sha256={sig}",
            }

            async with httpx.AsyncClient(timeout=10) as client:
                for wh in configs:
                    events = wh.events.split(",")
                    if "*" not in events and event_type not in events:
                        continue
                    try:
                        r = await client.post(wh.url, content=body, headers=headers)
                        log.info("webhook_delivered", url=wh.url, status=r.status_code)
                    except Exception as exc:
                        log.error("webhook_failed", url=wh.url, error=str(exc))
                        raise self.retry(
                            exc=exc, countdown=2 ** self.request.retries * 30
                        )

    asyncio.run(_run())
