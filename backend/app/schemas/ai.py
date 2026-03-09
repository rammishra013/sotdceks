"""
Pydantic v2 schemas for AI assistant (RAG) endpoints.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class AiAskRequest(BaseModel):
    """Payload for asking the AI assistant a question."""

    question: str
    analysis_session_id: UUID | None = None
    session_id: UUID | None = None  # explicit AI session to continue; None = new chat


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class AiAskResponse(BaseModel):
    """Response from the AI assistant."""

    answer: str
    session_id: UUID

    model_config = ConfigDict(from_attributes=True)


class AiMessageResponse(BaseModel):
    """Single chat message."""

    id: UUID
    role: str
    content: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AiSessionResponse(BaseModel):
    """Chat session summary."""

    id: UUID
    analysis_session_id: UUID | None = None
    title: str | None = None
    created_at: datetime
    message_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class AiIngestResponse(BaseModel):
    """Result of document ingestion."""

    chunks_indexed: int
    source_file: str


class AiDocumentSummary(BaseModel):
    """Summary of an indexed document source."""

    source_file: str
    doc_type: str
    chunk_count: int
    created_at: datetime


# ---------------------------------------------------------------------------
# Aliases / extra schemas used by the API router stubs
# ---------------------------------------------------------------------------

class AiIngestRequest(BaseModel):
    """Payload for ingesting a document into the RAG vector store."""

    source_file: str
    doc_type: str = "pdf"


class AiResponse(BaseModel):
    """Generic AI answer returned by the /ask endpoint."""

    answer: str
    sources: list[str] = []

    model_config = ConfigDict(from_attributes=True)


class AiHistoryResponse(BaseModel):
    """Single history entry for the /history endpoint."""

    id: UUID
    question: str
    answer: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
