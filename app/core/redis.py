import redis.asyncio as aioredis

from app.core.config import settings


def create_redis_client(redis_url: str) -> aioredis.Redis:
    pool = aioredis.BlockingConnectionPool.from_url(
        redis_url,
        max_connections=settings.REDIS_MAX_CONNECTIONS,
        timeout=30,
    )
    return aioredis.Redis(connection_pool=pool)
