"""
Pydantic schemas for user preferences.
"""

from pydantic import BaseModel


class NotificationPrefs(BaseModel):
    analysis_complete: bool = True
    report_generated: bool = True
    data_upload: bool = True
    security_alerts: bool = True


class UserPreferencesPayload(BaseModel):
    theme: str = "dark"
    unit_hz: bool = True
    session_timeout_minutes: int = 30
    notifications: NotificationPrefs = NotificationPrefs()


class UserPreferencesResponse(BaseModel):
    theme: str
    unit_hz: bool
    session_timeout_minutes: int
    notifications: NotificationPrefs

    model_config = {"from_attributes": True}
