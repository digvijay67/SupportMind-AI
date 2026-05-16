from pydantic import BaseModel, HttpUrl
from datetime import datetime
from typing import Any


class WebhookRegisterRequest(BaseModel):
    url: HttpUrl
    events: list[str] = ["*"]  # "*" means all events


class WebhookConfigOut(BaseModel):
    id: str
    url: str
    events: str
    active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class WebhookTriggerRequest(BaseModel):
    event_type: str
    payload: dict[str, Any] = {}


class WebhookPayload(BaseModel):
    event: str
    payload: dict[str, Any]
    ts: int
