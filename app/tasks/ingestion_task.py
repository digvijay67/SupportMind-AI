import asyncio
from app.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.services.ingestion import ingest_document
import structlog

log = structlog.get_logger()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60, name="tasks.process_document")
def process_document(self, document_id: str, file_path: str | None, org_id: str):
    async def _run():
        async with AsyncSessionLocal() as db:
            try:
                await ingest_document(document_id, file_path, org_id, db)
                from app.tasks.webhook_task import deliver_webhook
                deliver_webhook.delay(
                    org_id, "document.processed", {"document_id": document_id}
                )
                log.info("ingestion_task_done", document_id=document_id)
            except Exception as exc:
                from app.tasks.webhook_task import deliver_webhook
                deliver_webhook.delay(
                    org_id,
                    "document.failed",
                    {"document_id": document_id, "error": str(exc)},
                )
                raise self.retry(exc=exc)

    asyncio.run(_run())
