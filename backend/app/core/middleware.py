"""
Security middleware for Vibra360 — Phase 7.
Provides: security headers, Redis-backed rate limiting, request ID tracking.
"""

import time
import uuid
import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse

from app.config import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 1. Security Headers Middleware
# ---------------------------------------------------------------------------
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add OWASP-recommended security headers to every response."""

    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "0"  # modern best practice: rely on CSP
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=()"
        )
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"

        # HSTS only in production (when served behind TLS)
        if settings.ENVIRONMENT == "production":
            response.headers["Strict-Transport-Security"] = (
                "max-age=63072000; includeSubDomains; preload"
            )
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob:; "
                "font-src 'self'; "
                "connect-src 'self'; "
                "frame-ancestors 'none';"
            )

        return response


# ---------------------------------------------------------------------------
# 2. Rate Limiting Middleware (Redis-backed)
# ---------------------------------------------------------------------------
class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Token-bucket rate limiter backed by Redis.

    Limits:
    - Auth endpoints (/api/v1/auth/login, /register, etc.): 10 req/min
    - AI endpoints (/api/v1/ai/ask): 20 req/min
    - General API: 120 req/min
    """

    # Path prefixes and their (max_requests, window_seconds)
    RATE_LIMITS = {
        "/api/v1/auth/login": (10, 60),
        "/api/v1/auth/register": (5, 60),
        "/api/v1/auth/forgot-password": (5, 60),
        "/api/v1/auth/reset-password": (5, 60),
        "/api/v1/auth/verify-email": (10, 60),
        "/api/v1/ai/ask": (20, 60),
        "/api/v1/ai/ingest": (10, 60),
    }
    DEFAULT_LIMIT = (120, 60)  # 120 req/min for everything else

    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks
        if request.url.path in ("/health", "/docs", "/openapi.json"):
            return await call_next(request)

        # Skip in development if configured
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)

        client_ip = self._get_client_ip(request)
        path = request.url.path

        # Find the most specific rate limit
        max_requests, window = self.DEFAULT_LIMIT
        for prefix, limit in self.RATE_LIMITS.items():
            if path.startswith(prefix):
                max_requests, window = limit
                break

        # Check Redis counter
        try:
            from app.core.redis import get_redis
            redis = await get_redis()
            key = f"rate:{client_ip}:{path}"

            current = await redis.get(key)
            if current is not None and int(current) >= max_requests:
                retry_after = await redis.ttl(key)
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please try again later."},
                    headers={
                        "Retry-After": str(max(retry_after, 1)),
                        "X-RateLimit-Limit": str(max_requests),
                        "X-RateLimit-Remaining": "0",
                    },
                )

            pipe = redis.pipeline()
            pipe.incr(key)
            pipe.expire(key, window)
            results = await pipe.execute()
            current_count = results[0]

            response = await call_next(request)
            response.headers["X-RateLimit-Limit"] = str(max_requests)
            response.headers["X-RateLimit-Remaining"] = str(
                max(0, max_requests - current_count)
            )
            return response
        except Exception:
            # If Redis is down, allow the request but log
            logger.warning("Rate limiting unavailable (Redis error)")
            return await call_next(request)

    @staticmethod
    def _get_client_ip(request: Request) -> str:
        """Extract the real client IP, respecting X-Forwarded-For behind a proxy."""
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"


# ---------------------------------------------------------------------------
# 3. Request ID Middleware
# ---------------------------------------------------------------------------
class RequestIdMiddleware(BaseHTTPMiddleware):
    """Attach a unique request ID for tracing / log correlation."""

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


# ---------------------------------------------------------------------------
# 4. File Upload Size Limiter
# ---------------------------------------------------------------------------
MAX_UPLOAD_BYTES = 700 * 1024 * 1024  # 700 MB (for large initial CSV uploads)


class UploadSizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject requests with bodies exceeding the configured max upload size."""

    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > MAX_UPLOAD_BYTES:
            return JSONResponse(
                status_code=413,
                content={"detail": f"Request body too large. Maximum is {MAX_UPLOAD_BYTES // (1024*1024)} MB."},
            )
        return await call_next(request)
