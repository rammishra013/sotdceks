"""
Redis async connection helper.
"""

from redis.asyncio import Redis

from app.config import settings

# ---------------------------------------------------------------------------
# Module-level singleton (lazily initialised)
# ---------------------------------------------------------------------------
redis_client: Redis | None = None


async def get_redis() -> Redis:
    """Return (and lazily create) a shared async Redis connection."""
    global redis_client
    if redis_client is None:
        redis_client = Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
        )
    return redis_client
