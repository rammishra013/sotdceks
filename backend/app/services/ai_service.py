"""
AI RAG service — embedding, indexing, vector search, Gemini LLM calls, and Q&A.

Functions:
- embed_texts: Generate embeddings via sentence-transformers (all-MiniLM-L6-v2)
- chunk_text: Split text into overlapping word-based chunks
- index_document: Chunk + embed + store in pgvector
- index_file: Read file bytes (PDF, DOCX, CSV, TXT/MD) and index
- search_similar: Cosine-distance vector search over ai_documents
- llm_call: Call Google Gemini with retry/backoff
- ask_question: Full RAG pipeline — retrieve context, call LLM, persist messages
- auto_index_analysis: Convert BearingAssessment into indexed RAG documents
"""

import io
import logging
import time
from uuid import UUID

import google.generativeai as genai
from sqlalchemy import select, text as sa_text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models.ai import AiDocument, AiMessage, AiSession
from app.models.analysis import AnalysisSession, BearingAssessment
from app.models.asset import Asset

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level cache for the sentence-transformers model (lazy loaded)
# ---------------------------------------------------------------------------
_embedding_model = None

SYSTEM_PROMPT = (
    "You are NEXORA AI, an expert vibration analysis assistant specialising in "
    "predictive maintenance, bearing condition monitoring, and rotating machinery health. "
    "When equipment analysis data is provided, use it to give specific, data-driven answers "
    "about that equipment's condition (scores, stages, parameter values, recommendations). "
    "When asked about trends, harmonics, or recent analysis performance, reference the "
    "analysis data directly — state the actual scores and condition stage. "
    "Be concise but thorough. Use plain language that a maintenance engineer can act on. "
    "Never fabricate sensor readings or analysis scores. "
    "If analysis data is not available, say so clearly and answer from general knowledge."
)


# ── 1. Embedding ──────────────────────────────────────────────────────────


def _get_embedding_model():
    """Lazily load the sentence-transformers model on first use."""
    global _embedding_model
    if _embedding_model is None:
        logger.info("Loading sentence-transformers model all-MiniLM-L6-v2 ...")
        from sentence_transformers import SentenceTransformer

        _embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("Embedding model loaded (384 dimensions).")
    return _embedding_model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate 384-dim embeddings for a list of text strings.

    Returns a list of float-lists, one per input text.
    """
    if not texts:
        return []
    model = _get_embedding_model()
    embeddings = model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
    return [emb.tolist() for emb in embeddings]


# ── 2. Chunking ───────────────────────────────────────────────────────────


def chunk_text(
    text: str,
    chunk_size: int = 300,
    overlap: int = 50,
) -> list[str]:
    """Split *text* into word-based chunks with overlap.

    Parameters
    ----------
    text : str
        The input text to split.
    chunk_size : int
        Maximum number of words per chunk.
    overlap : int
        Number of words to overlap between consecutive chunks.

    Returns
    -------
    list[str]
        A list of chunk strings.  Always at least one chunk (even if empty).
    """
    words = text.split()
    if not words:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


# ── 3. Indexing ────────────────────────────────────────────────────────────


async def index_document(
    db: AsyncSession,
    text: str,
    source_file: str,
    doc_type: str = "MANUAL",
) -> int:
    """Chunk *text*, embed each chunk, and INSERT rows into ai_documents.

    Returns the number of chunks indexed.
    """
    chunks = chunk_text(text)
    if not chunks:
        return 0

    logger.info(
        "Indexing %d chunks from '%s' (type=%s)",
        len(chunks),
        source_file,
        doc_type,
    )

    embeddings = embed_texts(chunks)

    for idx, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        doc = AiDocument(
            source_file=source_file,
            doc_type=doc_type,
            chunk_index=idx,
            text=chunk,
            embedding=embedding,
        )
        db.add(doc)

    await db.flush()
    logger.info("Indexed %d chunks for '%s'.", len(chunks), source_file)
    return len(chunks)


# ── 4. File reading & indexing ─────────────────────────────────────────────


def _extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract text from a PDF using pdfplumber."""
    import pdfplumber

    text_parts: list[str] = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)


def _extract_text_from_docx(file_bytes: bytes) -> str:
    """Extract text from a DOCX using python-docx."""
    from docx import Document

    doc = Document(io.BytesIO(file_bytes))
    return "\n".join(para.text for para in doc.paragraphs if para.text.strip())


def _extract_text_from_csv(file_bytes: bytes) -> str:
    """Convert a CSV to a readable text representation via pandas."""
    import pandas as pd

    df = pd.read_csv(io.BytesIO(file_bytes))
    return df.to_string(index=False)


async def index_file(
    db: AsyncSession,
    file_bytes: bytes,
    filename: str,
) -> int:
    """Detect file type, extract text, and index into pgvector.

    Supported extensions: .pdf, .docx, .csv, .txt, .md

    Returns the number of chunks indexed.
    """
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    logger.info("index_file: processing '%s' (ext=%s, %d bytes)", filename, ext, len(file_bytes))

    try:
        if ext == "pdf":
            text = _extract_text_from_pdf(file_bytes)
        elif ext == "docx":
            text = _extract_text_from_docx(file_bytes)
        elif ext == "csv":
            text = _extract_text_from_csv(file_bytes)
        elif ext in ("txt", "md"):
            text = file_bytes.decode("utf-8")
        else:
            raise ValueError(f"Unsupported file type: .{ext}")
    except ValueError:
        raise
    except Exception as exc:
        logger.error("Failed to extract text from '%s': %s", filename, exc)
        raise ValueError(f"Could not extract text from '{filename}': {exc}") from exc

    if not text.strip():
        logger.warning("No text extracted from '%s'.", filename)
        return 0

    return await index_document(db, text, source_file=filename, doc_type="MANUAL")


# ── 5. Vector search ──────────────────────────────────────────────────────


async def search_similar(
    db: AsyncSession,
    query: str,
    top_k: int = 5,
) -> list[dict]:
    """Embed *query* and return the closest *top_k* document chunks.

    Uses pgvector's ``<->`` (L2 distance) operator.

    Returns a list of dicts with keys: text, source_file, doc_type, distance.
    """
    query_embedding = embed_texts([query])[0]

    result = await db.execute(
        sa_text(
            "SELECT id, text, source_file, doc_type, embedding <-> :vec AS distance "
            "FROM ai_documents ORDER BY embedding <-> :vec LIMIT :k"
        ),
        {"vec": str(query_embedding), "k": top_k},
    )
    rows = result.fetchall()

    return [
        {
            "text": row.text,
            "source_file": row.source_file,
            "doc_type": row.doc_type,
            "distance": float(row.distance),
        }
        for row in rows
    ]


# ── 6. LLM call (Google Gemini) ───────────────────────────────────────────


def llm_call(
    prompt: str,
    system_context: str = "",
    max_tokens: int = 512,
    temperature: float = 0.3,
) -> str:
    """Call Google Gemini and return the generated text.

    Retries up to 3 times with exponential backoff (1s / 2s / 4s).
    """
    if not settings.GOOGLE_API_KEY:
        raise RuntimeError(
            "GOOGLE_API_KEY is not configured. Set it in .env or environment."
        )

    genai.configure(api_key=settings.GOOGLE_API_KEY)

    generation_config = genai.types.GenerationConfig(
        max_output_tokens=max_tokens,
        temperature=temperature,
    )

    model = genai.GenerativeModel(
        model_name=settings.GEMINI_MODEL,
        system_instruction=system_context or None,
        generation_config=generation_config,
    )

    backoff_seconds = [1, 2, 4]
    last_error: Exception | None = None

    for attempt in range(3):
        try:
            response = model.generate_content(prompt)
            return response.text
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                wait = backoff_seconds[attempt]
                logger.warning(
                    "Gemini call attempt %d failed (%s). Retrying in %ds ...",
                    attempt + 1,
                    exc,
                    wait,
                )
                time.sleep(wait)
            else:
                logger.error(
                    "Gemini call failed after 3 attempts: %s", exc,
                )

    raise RuntimeError(f"Gemini LLM call failed after 3 attempts: {last_error}")


# ── 7. Ask question (full RAG pipeline) ───────────────────────────────────


async def _find_or_create_ai_session(
    db: AsyncSession,
    question: str,
    session_id: UUID | None,
    user_id: UUID | None,
    analysis_session_id: UUID | None,
) -> AiSession:
    """Return an existing AiSession or create and flush a new one."""
    ai_session: AiSession | None = None

    if session_id is not None:
        result = await db.execute(
            select(AiSession).where(
                AiSession.id == session_id,
                AiSession.user_id == user_id,
            )
        )
        ai_session = result.scalar_one_or_none()

    if ai_session is None:
        title = question[:80].strip()
        if len(question) > 80:
            title = title.rsplit(" ", 1)[0] + "..."
        ai_session = AiSession(
            user_id=user_id,
            analysis_session_id=analysis_session_id,
            title=title,
        )
        db.add(ai_session)
        await db.flush()

    return ai_session


async def _load_conversation_history(
    db: AsyncSession,
    ai_session: AiSession,
) -> tuple[list, str]:
    """Load recent messages for a session and format them as a string.

    Returns (history_msgs, conversation_history_str).
    """
    history_result = await db.execute(
        select(AiMessage)
        .where(AiMessage.session_id == ai_session.id)
        .order_by(AiMessage.created_at.desc())
        .limit(10)
    )
    history_msgs = list(reversed(history_result.scalars().all()))
    conversation_history = ""
    if history_msgs:
        lines = []
        for m in history_msgs:
            role_label = "User" if m.role == "user" else "Assistant"
            lines.append(f"{role_label}: {m.content}")
        conversation_history = "\n".join(lines)
    return history_msgs, conversation_history


async def _load_analysis_context_for_session(
    db: AsyncSession,
    ai_session: AiSession,
    analysis_session_id: UUID | None,
    user_id: UUID | None,
) -> str:
    """Resolve and build analysis context text for the RAG prompt."""
    effective_analysis_id = analysis_session_id or ai_session.analysis_session_id
    if effective_analysis_id:
        return await _build_analysis_context(db, effective_analysis_id)

    if user_id:
        from app.models.analysis import AnalysisSession as AnalysisSessionModel
        latest = await db.execute(
            select(AnalysisSessionModel)
            .where(AnalysisSessionModel.started_by_user_id == user_id)
            .order_by(AnalysisSessionModel.created_at.desc())
            .limit(1)
        )
        latest_session = latest.scalar_one_or_none()
        if latest_session:
            return await _build_analysis_context(db, latest_session.id)

    return ""


async def _retrieve_rag_context(db: AsyncSession, question: str) -> str:
    """Search pgvector for relevant chunks and return a formatted string."""
    try:
        similar_docs = await search_similar(db, question, top_k=8)
    except Exception as exc:
        logger.warning("Vector search failed, continuing without RAG context: %s", exc)
        similar_docs = []

    if similar_docs:
        doc_snippets = [f"[{i}] {doc['text']}" for i, doc in enumerate(similar_docs, 1)]
        return "\n\n".join(doc_snippets)

    return ""


def _build_rag_prompt(
    question: str,
    rag_context: str,
    analysis_context: str,
    conversation_history: str,
) -> str:
    """Assemble the full LLM prompt from context parts."""
    parts: list[str] = []
    if rag_context:
        parts.append(f"Knowledge base context:\n{rag_context}")
    if analysis_context:
        parts.append(f"Equipment analysis data:\n{analysis_context}")
    if conversation_history:
        parts.append(f"Conversation so far:\n{conversation_history}")
    parts.append(f"User: {question}")
    return "\n\n---\n\n".join(parts)


async def ask_question(
    db: AsyncSession,
    question: str,
    analysis_session_id: UUID | None = None,
    user_id: UUID | None = None,
    session_id: UUID | None = None,
) -> dict:
    """Run the full RAG pipeline: retrieve, augment, generate, and persist.

    Steps
    -----
    1. Find or create an AiSession (uses explicit session_id to continue a chat,
       or creates a new session when session_id is None — true "New Chat" behaviour).
    2. Load conversation history from the session for context.
    3. Load analysis context (from explicit analysis_session_id or the user's
       most recent analysis session when none is given).
    4. Search pgvector for relevant document chunks.
    5. Build a prompt combining all context, conversation history, and question.
    6. Call Gemini.
    7. Persist both messages.
    8. Return ``{"answer": str, "session_id": UUID}``.
    """
    ai_session = await _find_or_create_ai_session(
        db, question, session_id, user_id, analysis_session_id
    )

    history_msgs, conversation_history = await _load_conversation_history(db, ai_session)

    analysis_context = await _load_analysis_context_for_session(
        db, ai_session, analysis_session_id, user_id
    )

    rag_context = await _retrieve_rag_context(db, question)

    full_prompt = _build_rag_prompt(
        question, rag_context, analysis_context, conversation_history
    )

    answer = llm_call(
        prompt=full_prompt,
        system_context=SYSTEM_PROMPT,
        max_tokens=2048,
        temperature=0.3,
    )

    db.add(AiMessage(session_id=ai_session.id, role="user", content=question))
    db.add(AiMessage(session_id=ai_session.id, role="assistant", content=answer))
    await db.flush()

    logger.info(
        "ask_question: session=%s, question_len=%d, answer_len=%d, history_turns=%d",
        ai_session.id,
        len(question),
        len(answer),
        len(history_msgs),
    )

    return {
        "answer": answer,
        "session_id": ai_session.id,
    }


def _format_bearing_assessment_lines(ba) -> list[str]:
    """Format a single BearingAssessment as a list of context lines."""
    lines: list[str] = [
        f"Drive end: {ba.drive_end}",
        f"Overall score: {ba.overall_score}",
        f"Condition stage: {ba.condition_stage} ({ba.condition_label})",
    ]
    if ba.parameters and isinstance(ba.parameters, dict):
        param_lines = [f"  - {name}: {value}" for name, value in ba.parameters.items()]
        lines.append("Parameter scores:\n" + "\n".join(param_lines))
    if ba.recommendation:
        lines.append(f"Recommendation: {ba.recommendation}")
    return lines


async def _build_analysis_context(
    db: AsyncSession,
    analysis_session_id: UUID,
) -> str:
    """Build a human-readable analysis context string from the DB."""
    result = await db.execute(
        select(AnalysisSession)
        .options(
            selectinload(AnalysisSession.asset),
            selectinload(AnalysisSession.bearing_assessments),
        )
        .where(AnalysisSession.id == analysis_session_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        logger.warning("AnalysisSession %s not found.", analysis_session_id)
        return ""

    parts: list[str] = []

    # Asset / equipment info
    if session.asset:
        parts.append(f"Equipment: {session.asset.name} (type: {session.asset.asset_type})")

    # Measurement date range (from session config, not DB timestamp)
    cfg = session.config or {}
    date_from = cfg.get("date_from", "")
    date_to = cfg.get("date_to", "")
    if date_from and date_to:
        parts.append(f"Measurement period: {date_from[:10]} to {date_to[:10]}")

    # Bearing assessments
    for ba in session.bearing_assessments:
        parts.extend(_format_bearing_assessment_lines(ba))

    return "\n".join(parts)


# ── 8. Auto-index analysis ────────────────────────────────────────────────


def _resolve_measurement_period(cfg: dict) -> str:
    """Derive a human-readable measurement period string from session config."""
    date_from = cfg.get("date_from", "")
    date_to = cfg.get("date_to", "")
    if date_from and date_to:
        return f"{date_from[:10]} to {date_to[:10]}"
    if date_from:
        return f"from {date_from[:10]}"
    return "N/A"


def _format_bearing_assessment_text(
    ba: BearingAssessment,
    equipment_name: str,
    measurement_period: str,
) -> str:
    """Format a BearingAssessment as a structured text report."""
    lines: list[str] = [
        "Vibration Analysis Report",
        f"Equipment: {equipment_name}",
        f"Measurement period: {measurement_period}",
        f"Drive End: {ba.drive_end}",
        f"Overall Score: {ba.overall_score}",
        f"Condition Stage: {ba.condition_stage} ({ba.condition_label})",
    ]

    if ba.parameters and isinstance(ba.parameters, dict):
        lines.append("Parameter Scores:")
        for name, value in ba.parameters.items():
            lines.append(f"  {name}: {value}")

    if ba.recommendation:
        lines.append(f"Recommendation: {ba.recommendation}")

    return "\n".join(lines)


async def auto_index_analysis(
    db: AsyncSession,
    analysis_session_id: UUID,
) -> int:
    """Convert a completed analysis session into indexed RAG documents.

    Loads BearingAssessment + Asset data, formats it as structured text,
    and indexes it into pgvector as doc_type="REPORT".

    Returns the number of chunks indexed.
    """
    result = await db.execute(
        select(AnalysisSession)
        .options(
            selectinload(AnalysisSession.asset),
            selectinload(AnalysisSession.bearing_assessments),
        )
        .where(AnalysisSession.id == analysis_session_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        logger.warning(
            "auto_index_analysis: AnalysisSession %s not found.", analysis_session_id,
        )
        return 0

    equipment_name = session.asset.name if session.asset else "Unknown Equipment"
    measurement_period = _resolve_measurement_period(session.config or {})

    total_chunks = 0

    for ba in session.bearing_assessments:
        report_text = _format_bearing_assessment_text(ba, equipment_name, measurement_period)
        source_label = f"analysis_{analysis_session_id}_{ba.drive_end}"

        count = await index_document(
            db,
            report_text,
            source_file=source_label,
            doc_type="REPORT",
        )
        total_chunks += count

    logger.info(
        "auto_index_analysis: indexed %d chunks for session %s",
        total_chunks,
        analysis_session_id,
    )
    return total_chunks
