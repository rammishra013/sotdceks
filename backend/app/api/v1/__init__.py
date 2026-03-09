"""
API v1 router — aggregates all domain routers under a single prefix.
"""

from fastapi import APIRouter, Depends

from app.api.deps import check_subscription
from app.api.v1.auth import router as auth_router
from app.api.v1.data import router as data_router
from app.api.v1.analysis import router as analysis_router
from app.api.v1.equipment import router as equipment_router
from app.api.v1.reports import router as reports_router
from app.api.v1.ai import router as ai_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.admin import router as admin_router
from app.api.v1.preferences import router as preferences_router
from app.api.v1.search import router as search_router
from app.api.v1.developer import router as developer_router

api_router = APIRouter()

# Auth and developer routers — NO subscription check
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(developer_router, prefix="/developer", tags=["developer"])

# All other routers — subscription check enforced
_sub_deps = [Depends(check_subscription)]
api_router.include_router(data_router, prefix="/data", tags=["data"], dependencies=[*_sub_deps])
api_router.include_router(analysis_router, prefix="/analysis", tags=["analysis"], dependencies=[*_sub_deps])
api_router.include_router(equipment_router, prefix="/equipment", tags=["equipment"], dependencies=[*_sub_deps])
api_router.include_router(reports_router, prefix="/reports", tags=["reports"], dependencies=[*_sub_deps])
api_router.include_router(ai_router, prefix="/ai", tags=["ai"], dependencies=[*_sub_deps])
api_router.include_router(notifications_router, prefix="/notifications", tags=["notifications"], dependencies=[*_sub_deps])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"], dependencies=[*_sub_deps])
api_router.include_router(preferences_router, prefix="/preferences", tags=["preferences"], dependencies=[*_sub_deps])
api_router.include_router(search_router, prefix="/search", tags=["search"], dependencies=[*_sub_deps])
