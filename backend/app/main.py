"""
Vibra360 API — FastAPI entry point.
"""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_router
from app.config import settings
from app.core.database import engine  # noqa: F401 – imported so Alembic/init can reference it
from app.core.middleware import (
    RateLimitMiddleware,
    RequestIdMiddleware,
    SecurityHeadersMiddleware,
    UploadSizeLimitMiddleware,
)

# Configure root logger so all app modules (services, etc.) show output
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s: %(message)s")  # NOSONAR — standard app logging config

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler — runs on startup and shutdown."""
    logger.info("Vibra360 API starting up … (env=%s)", settings.ENVIRONMENT)
    # Ensure the platform developer account always exists
    from app.core.dev_seed import ensure_developer_account, ensure_subscription
    await ensure_developer_account()
    await ensure_subscription()
    yield
    logger.info("Vibra360 API shutting down …")


app = FastAPI(
    title="NEXORA API",
    version="1.0.0",
    lifespan=lifespan,
    # Disable docs in production
    docs_url="/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url="/redoc" if settings.ENVIRONMENT != "production" else None,
)

# ---------------------------------------------------------------------------
# Middleware (order matters: last added = first executed)
# ---------------------------------------------------------------------------

# 1. Security headers on every response
app.add_middleware(SecurityHeadersMiddleware)

# 2. Rate limiting (Redis-backed, configurable)
app.add_middleware(RateLimitMiddleware)

# 3. Upload size limit (50 MB)
app.add_middleware(UploadSizeLimitMiddleware)

# 4. Request ID for tracing
app.add_middleware(RequestIdMiddleware)

# 5. CORS — configurable origins from settings
allowed_origins = [o.strip() for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(api_router, prefix="/api/v1")


# ---------------------------------------------------------------------------
# Health-check
# ---------------------------------------------------------------------------
@app.get("/health", tags=["health"])
async def health_check():
    """Return a simple health-check payload."""
    return {"status": "ok", "version": "1.0.0", "environment": settings.ENVIRONMENT}
