"""
Pydantic v2 schemas for notifications.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class NotificationResponse(BaseModel):
    """Public notification representation."""

    id: UUID
    type: str | None = None
    title: str
    message: str | None = None
    severity: str = "info"
    read: bool = False
    read_at: datetime | None = None
    entity_type: str | None = None
    entity_id: UUID | None = None
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class NotificationUpdate(BaseModel):
    """Mark a notification as read/unread."""

    read: bool


class UnreadCountResponse(BaseModel):
    """Unread notification count."""

    count: int
