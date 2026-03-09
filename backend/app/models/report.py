"""
Reporting model.
"""

import uuid

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class Report(Base):
    __tablename__ = "reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_session_id = Column(
        UUID(as_uuid=True), ForeignKey("analysis_sessions.id"), index=True
    )
    generated_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    format = Column(Text)
    status = Column(Text, default="pending")  # pending | complete | failed
    storage_path = Column(Text)
    file_size_bytes = Column(BigInteger)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    analysis_session = relationship("AnalysisSession")
    user = relationship("User")
