import json
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
from app.models.analytics import QueryLog
from app.models.document import Document
import structlog

log = structlog.get_logger()


async def log_query(
    org_id: str,
    question: str,
    answer: str,
    response_time_ms: int,
    cache_hit: bool,
    db: AsyncSession,
    doc_ids: list[str] | None = None,
) -> None:
    entry = QueryLog(
        org_id=org_id,
        question=question,
        answer=answer,
        response_time_ms=response_time_ms,
        cache_hit=cache_hit,
        doc_ids_used=json.dumps(doc_ids) if doc_ids else None,
    )
    db.add(entry)
    await db.flush()
    log.debug("query_logged", org_id=org_id, ms=response_time_ms, cache=cache_hit)


async def get_summary(org_id: str, db: AsyncSession, period_days: int = 7) -> dict:
    since = datetime.now(timezone.utc) - timedelta(days=period_days)

    total_result = await db.execute(
        select(func.count(QueryLog.id), func.avg(QueryLog.response_time_ms))
        .where(QueryLog.org_id == org_id)
        .where(QueryLog.created_at >= since)
    )
    total_queries, avg_rt = total_result.one()

    cache_hit_result = await db.execute(
        select(func.count(QueryLog.id))
        .where(QueryLog.org_id == org_id)
        .where(QueryLog.cache_hit.is_(True))
        .where(QueryLog.created_at >= since)
    )
    cache_hits = cache_hit_result.scalar() or 0

    doc_result = await db.execute(
        select(func.count(Document.id)).where(Document.org_id == org_id)
    )
    total_docs = doc_result.scalar() or 0

    total_queries = total_queries or 0
    cache_hit_rate = (cache_hits / total_queries * 100) if total_queries else 0.0

    return {
        "total_queries": total_queries,
        "avg_response_time_ms": round(avg_rt or 0, 2),
        "total_documents": total_docs,
        "cache_hit_rate": round(cache_hit_rate, 2),
        "period_days": period_days,
    }


async def get_top_questions(
    org_id: str, db: AsyncSession, period_days: int = 7, limit: int = 10
) -> list[dict]:
    since = datetime.now(timezone.utc) - timedelta(days=period_days)

    result = await db.execute(
        select(
            QueryLog.question,
            func.count(QueryLog.id).label("count"),
            func.max(QueryLog.created_at).label("last_asked"),
        )
        .where(QueryLog.org_id == org_id)
        .where(QueryLog.created_at >= since)
        .group_by(QueryLog.question)
        .order_by(text("count DESC"))
        .limit(limit)
    )

    return [
        {"question": row.question, "count": row.count, "last_asked": row.last_asked}
        for row in result.all()
    ]
