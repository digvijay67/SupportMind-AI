import hashlib
import hmac
import json
import time

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.analytics import WebhookConfig
from app.config import settings
import structlog

log = structlog.get_logger()


def _sign_payload(body: str) -> str:
    return hmac.new(
        settings.webhook_secret.encode(), body.encode(), hashlib.sha256
    ).hexdigest()


async def dispatch_webhook(
    org_id: str, event_type: str, payload: dict, db: AsyncSession
) -> list[dict]:
    result = await db.execute(
        select(WebhookConfig).where(
            WebhookConfig.org_id == org_id, WebhookConfig.active.is_(True)
        )
    )
    configs = result.scalars().all()

    body_data = {"event": event_type, "payload": payload, "ts": int(time.time())}
    body = json.dumps(body_data)
    sig = _sign_payload(body)
    headers = {
        "Content-Type": "application/json",
        "X-SupportMind-Signature": f"sha256={sig}",
    }

    results = []
    async with httpx.AsyncClient(timeout=10) as client:
        for wh in configs:
            events = wh.events.split(",")
            if "*" not in events and event_type not in events:
                continue
            try:
                r = await client.post(wh.url, content=body, headers=headers)
                log.info("webhook_delivered", url=wh.url, status=r.status_code)
                results.append({"url": wh.url, "status": r.status_code, "ok": r.is_success})
            except Exception as exc:
                log.error("webhook_error", url=wh.url, error=str(exc))
                results.append({"url": wh.url, "error": str(exc), "ok": False})

    return results
