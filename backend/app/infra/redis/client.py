from redis.asyncio import Redis

from app.core.config import Settings

WORKER_HEARTBEAT_KEY = "trustcheck:worker:heartbeat"


def create_redis_client(settings: Settings) -> Redis:
    """Create an async Redis client."""
    return Redis.from_url(settings.redis_url, decode_responses=True)  # type: ignore[no-any-return]


async def ping_redis(client: Redis) -> bool:
    """Verify Redis connectivity."""
    return bool(await client.ping())


async def worker_is_alive(client: Redis) -> bool:
    """Check whether the arq worker heartbeat key is present."""
    return bool(await client.exists(WORKER_HEARTBEAT_KEY))
