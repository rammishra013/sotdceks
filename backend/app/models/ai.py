"""
AI & ML models: documents with vector embeddings, chat sessions, ML model registry.
"""

import uuid

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector

from app.core.database import Base


class AiDocument(Base):
    """RAG document store with pgvector embedding column."""

    __tablename__ = "ai_documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_file = Column(Text)
    doc_type = Column(Text)
    chunk_index = Column(Integer)
    text = Column(Text)
    embedding = Column(Vector(384))
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    organization = relationship("Organization")


class AiSession(Base):
    __tablename__ = "ai_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    analysis_session_id = Column(UUID(as_uuid=True), ForeignKey("analysis_sessions.id"))
    title = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("User")
    analysis_session = relationship("AnalysisSession")
    messages = relationship("AiMessage", back_populates="session", lazy="selectin")


class AiMessage(Base):
    __tablename__ = "ai_messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("ai_sessions.id"))
    role = Column(Text)
    content = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    session = relationship("AiSession", back_populates="messages")


class MlModel(Base):
    __tablename__ = "ml_models"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text)
    version = Column(Text)
    model_type = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class MlPrediction(Base):
    __tablename__ = "ml_predictions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_session_id = Column(UUID(as_uuid=True), ForeignKey("analysis_sessions.id"))
    model_id = Column(UUID(as_uuid=True), ForeignKey("ml_models.id"))
    prediction = Column(Text)
    confidence = Column(Float)

    # Relationships
    analysis_session = relationship("AnalysisSession")
    model = relationship("MlModel")
