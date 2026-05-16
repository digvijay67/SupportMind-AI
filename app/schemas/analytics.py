from pydantic import BaseModel
from datetime import datetime


class AnalyticsSummary(BaseModel):
    total_queries: int
    avg_response_time_ms: float
    total_documents: int
    cache_hit_rate: float
    period_days: int = 7


class TopQuestion(BaseModel):
    question: str
    count: int
    last_asked: datetime


class TopQuestionsOut(BaseModel):
    questions: list[TopQuestion]
    period_days: int = 7
