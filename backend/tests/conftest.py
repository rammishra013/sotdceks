"""
Shared pytest fixtures for the Vibra360 backend test suite.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from jose import jwt

from app.config import settings
from app.main import app


@pytest_asyncio.fixture(scope="session")
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Yield an async HTTP test client backed by the FastAPI application."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:  # NOSONAR — test-only ASGI base URL
        yield ac


def _make_access_token(
    sub: str = "00000000-0000-0000-0000-000000000001",
    expire_minutes: int = 15,
    token_type: str = "access",
    extra: dict | None = None,
) -> str:
    """Create a valid JWT access token for testing."""
    payload = {
        "sub": sub,
        "type": token_type,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=expire_minutes),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def _make_expired_token(sub: str = "00000000-0000-0000-0000-000000000001") -> str:
    """Create an expired JWT token."""
    payload = {
        "sub": sub,
        "type": "access",
        "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


@pytest.fixture
def valid_token() -> str:
    """Return a syntactically valid JWT access token."""
    return _make_access_token()


@pytest.fixture
def expired_token() -> str:
    """Return an expired JWT token."""
    return _make_expired_token()


@pytest.fixture
def refresh_type_token() -> str:
    """Return a JWT with type=refresh (should be rejected by access-token guards)."""
    return _make_access_token(token_type="refresh")


@pytest.fixture
def no_sub_token() -> str:
    """Return a JWT without a 'sub' claim."""
    payload = {
        "type": "access",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


@pytest.fixture
def wrong_secret_token() -> str:
    """Return a JWT signed with the wrong secret."""
    payload = {
        "sub": "00000000-0000-0000-0000-000000000001",
        "type": "access",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
    }
    return jwt.encode(payload, "wrong-secret-key", algorithm=settings.JWT_ALGORITHM)


@pytest.fixture
def make_token():
    """Factory fixture for creating custom test tokens."""
    return _make_access_token
