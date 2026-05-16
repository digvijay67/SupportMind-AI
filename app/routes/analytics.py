from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.analytics import AnalyticsSummary, TopQuestionsOut
from app.services.analytics import get_summary, get_top_questions

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])
ORG_ID = "default"


@router.get("/summary", response_model=AnalyticsSummary)
async def analytics_summary(
    period_days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
):
    data = await get_summary(ORG_ID, db, period_days=period_days)
    return AnalyticsSummary(**data)


@router.get("/top-questions", response_model=TopQuestionsOut)
async def top_questions(
    period_days: int = Query(7, ge=1, le=90),
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    questions = await get_top_questions(ORG_ID, db, period_days=period_days, limit=limit)
    return TopQuestionsOut(questions=questions, period_days=period_days)
