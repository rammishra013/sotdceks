"""
Notification model for user alerts and system messages.
"""

import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    type = Column(Text, index=True)  # analysis_complete, report_ready, alert, system
    title = Column(Text, nullable=False)
    message = Column(Text)
    severity = Column(Text, default="info")  # info, warning, error, success
    read = Column(Boolean, default=False)
    read_at = Column(DateTime(timezone=True))
    entity_type = Column(Text)  # analysis, report, equipment, etc.
    entity_id = Column(UUID(as_uuid=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("User")
