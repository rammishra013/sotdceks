"""
Global search endpoint — searches across equipment, analyses, and reports.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_db
from app.models.analysis import AnalysisSession
from app.models.asset import Asset
from app.models.report import Report
from app.models.user import User

router = APIRouter()


@router.get("")
async def global_search(
    q: str = Query(..., min_length=2),
    limit: int = 5,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Search across equipment, analysis sessions, and reports."""
    pattern = f"%{q}%"
    results: dict[str, list] = {"equipment": [], "analyses": [], "reports": []}

    # Equipment (name or code)
    eq_result = await db.execute(
        select(Asset)
        .where(or_(Asset.name.ilike(pattern), Asset.code.ilike(pattern)))
        .limit(limit)
    )
    for a in eq_result.scalars().all():
        results["equipment"].append({
            "id": str(a.id),
            "name": a.name,
            "asset_type": a.asset_type,
            "code": a.code,
        })

    # Analysis sessions — search by status, type, or parent asset name
    an_result = await db.execute(
        select(AnalysisSession)
        .join(Asset, AnalysisSession.asset_id == Asset.id, isouter=True)
        .where(
            or_(
                AnalysisSession.status.ilike(pattern),
                AnalysisSession.analysis_type.ilike(pattern),
                Asset.name.ilike(pattern),
            )
        )
        .options(selectinload(AnalysisSession.asset))
        .order_by(AnalysisSession.created_at.desc())
        .limit(limit)
    )
    for s in an_result.scalars().all():
        results["analyses"].append({
            "id": str(s.id),
            "asset_name": s.asset.name if s.asset else None,
            "analysis_type": s.analysis_type,
            "status": s.status,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        })

    # Reports — search by format, status, or parent asset name
    rp_result = await db.execute(
        select(Report)
        .join(AnalysisSession, Report.analysis_session_id == AnalysisSession.id, isouter=True)
        .join(Asset, AnalysisSession.asset_id == Asset.id, isouter=True)
        .where(
            or_(
                Report.format.ilike(pattern),
                Report.status.ilike(pattern),
                Asset.name.ilike(pattern),
            )
        )
        .options(
            selectinload(Report.analysis_session).selectinload(AnalysisSession.asset)
        )
        .order_by(Report.created_at.desc())
        .limit(limit)
    )
    for r in rp_result.scalars().all():
        asset_name = None
        if r.analysis_session and r.analysis_session.asset:
            asset_name = r.analysis_session.asset.name
        results["reports"].append({
            "id": str(r.id),
            "asset_name": asset_name,
            "format": r.format,
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        })

    return results
