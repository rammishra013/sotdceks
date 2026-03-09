"""
User preferences model — stores per-user settings as JSONB.
"""

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.core.database import Base

DEFAULT_PREFERENCES = {
    "theme": "dark",
    "unit_hz": True,
    "session_timeout_minutes": 30,
    "notifications": {
        "analysis_complete": True,
        "report_generated": True,
        "data_upload": True,
        "security_alerts": True,
    },
}


class UserPreference(Base):
    __tablename__ = "user_preferences"

    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    preferences = Column(JSONB, nullable=False, default=DEFAULT_PREFERENCES)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
