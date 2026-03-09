"""
User preferences endpoints — get and update per-user settings.
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.preference import DEFAULT_PREFERENCES, UserPreference
from app.models.user import User
from app.schemas.preference import UserPreferencesPayload, UserPreferencesResponse

router = APIRouter()


@router.get("", response_model=UserPreferencesResponse)
async def get_preferences(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the current user's preferences (or defaults if none stored)."""
    result = await db.execute(
        select(UserPreference).where(UserPreference.user_id == user.id)
    )
    pref = result.scalar_one_or_none()
    if pref is None:
        return UserPreferencesResponse(**DEFAULT_PREFERENCES)
    data = dict(DEFAULT_PREFERENCES)
    data.update(pref.preferences or {})
    return UserPreferencesResponse(**data)


@router.put("", response_model=UserPreferencesResponse)
async def update_preferences(
    payload: UserPreferencesPayload,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create or update the current user's preferences."""
    result = await db.execute(
        select(UserPreference).where(UserPreference.user_id == user.id)
    )
    pref = result.scalar_one_or_none()

    prefs_dict = payload.model_dump()

    if pref is None:
        pref = UserPreference(user_id=user.id, preferences=prefs_dict)
        db.add(pref)
    else:
        pref.preferences = prefs_dict

    await db.commit()
    await db.refresh(pref)
    return UserPreferencesResponse(**pref.preferences)
