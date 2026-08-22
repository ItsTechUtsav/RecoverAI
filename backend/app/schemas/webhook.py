from typing import Any

from pydantic import BaseModel


class WebhookEventRequest(BaseModel):
    event_id: str
    event_type: str
    payload: dict[str, Any]