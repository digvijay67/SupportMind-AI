from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
import uuid


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4096)
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))


class SourceChunk(BaseModel):
    content: str
    document_id: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceChunk]
    session_id: str
    response_time_ms: int
    cache_hit: bool


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    sources: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationOut(BaseModel):
    id: str
    session_id: str
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
