from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from app.models.document import DocumentStatus


class DocumentOut(BaseModel):
    id: str
    org_id: str
    name: str
    source_type: str
    source_url: Optional[str] = None
    status: DocumentStatus
    chunk_count: int
    error_msg: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentListOut(BaseModel):
    id: str
    name: str
    source_type: str
    status: DocumentStatus
    chunk_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ChunkOut(BaseModel):
    id: str
    document_id: str
    content: str
    page_num: Optional[int] = None
    token_count: int

    model_config = {"from_attributes": True}
