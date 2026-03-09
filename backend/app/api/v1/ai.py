"""
AI assistant (RAG) endpoints — document ingestion, question answering, history.
"""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_db, require_developer, require_permissions
from app.models.ai import AiDocument, AiMessage, AiSession
from app.models.user import User
from app.schemas.ai import (
    AiAskRequest,
    AiAskResponse,
    AiDocumentSummary,
    AiIngestResponse,
    AiMessageResponse,
    AiSessionResponse,
)
from app.services import ai_service

router = APIRouter()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Ask the AI
# ---------------------------------------------------------------------------
@router.post("/ask", response_model=AiAskResponse)
async def ask_ai(
    payload: AiAskRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Ask the AI assistant a question, optionally scoped to an analysis session."""
    try:
        result = await ai_service.ask_question(
            db=db,
            question=payload.question,
            analysis_session_id=payload.analysis_session_id,
            user_id=user.id,
            session_id=payload.session_id,
        )
        await db.commit()
        return AiAskResponse(answer=result["answer"], session_id=result["session_id"])
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception("Error in ask_ai: %s", e)
        raise HTTPException(status_code=500, detail="Failed to generate AI response")


# ---------------------------------------------------------------------------
# Chat sessions
# ---------------------------------------------------------------------------
@router.get("/sessions", response_model=list[AiSessionResponse])
async def list_sessions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the current user's AI chat sessions."""
    result = await db.execute(
        select(AiSession)
        .options(selectinload(AiSession.messages))
        .where(AiSession.user_id == user.id)
        .order_by(AiSession.created_at.desc())
    )
    sessions = result.scalars().all()
    return [
        AiSessionResponse(
            id=s.id,
            analysis_session_id=s.analysis_session_id,
            title=s.title,
            created_at=s.created_at,
            message_count=len(s.messages) if s.messages else 0,
        )
        for s in sessions
    ]


@router.get("/sessions/{session_id}/messages", response_model=list[AiMessageResponse])
async def get_session_messages(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get all messages for a chat session."""
    result = await db.execute(
        select(AiSession)
        .options(selectinload(AiSession.messages))
        .where(AiSession.id == session_id, AiSession.user_id == user.id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    messages = sorted(session.messages, key=lambda m: m.created_at)
    return [
        AiMessageResponse(
            id=m.id,
            role=m.role,
            content=m.content,
            created_at=m.created_at,
        )
        for m in messages
    ]


# ---------------------------------------------------------------------------
# Document ingestion (developer only)
# ---------------------------------------------------------------------------
@router.post("/ingest", response_model=AiIngestResponse, status_code=202)
async def ingest_document(
    file: UploadFile = File(...),
    user: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Upload and ingest a document (PDF/DOCX/CSV/TXT/MD) into the RAG vector store."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Empty file")

    try:
        chunks = await ai_service.index_file(db, file_bytes, file.filename)
        await db.commit()
        return AiIngestResponse(chunks_indexed=chunks, source_file=file.filename)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Error ingesting document: %s", e)
        raise HTTPException(status_code=500, detail="Failed to ingest document")


# ---------------------------------------------------------------------------
# Document management (developer only)
# ---------------------------------------------------------------------------
@router.get("/documents", response_model=list[AiDocumentSummary])
async def list_documents(
    user: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """List indexed documents grouped by source file."""
    result = await db.execute(
        select(
            AiDocument.source_file,
            AiDocument.doc_type,
            func.count(AiDocument.id).label("chunk_count"),
            func.min(AiDocument.created_at).label("created_at"),
        )
        .group_by(AiDocument.source_file, AiDocument.doc_type)
        .order_by(func.min(AiDocument.created_at).desc())
    )
    rows = result.all()
    return [
        AiDocumentSummary(
            source_file=row.source_file,
            doc_type=row.doc_type,
            chunk_count=row.chunk_count,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete an AI chat session and all its messages."""
    result = await db.execute(
        select(AiSession).where(AiSession.id == session_id, AiSession.user_id == user.id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    await db.execute(delete(AiMessage).where(AiMessage.session_id == session_id))
    await db.execute(delete(AiSession).where(AiSession.id == session_id))
    await db.commit()


@router.delete("/documents/{source_file}")
async def delete_document(
    source_file: str,
    user: User = Depends(require_developer),
    db: AsyncSession = Depends(get_db),
):
    """Delete all chunks for a given source file from the knowledge base."""
    result = await db.execute(
        delete(AiDocument).where(AiDocument.source_file == source_file)
    )
    await db.commit()
    return {"deleted": result.rowcount, "source_file": source_file}
