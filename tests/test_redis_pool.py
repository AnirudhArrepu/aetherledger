import redis.asyncio as aioredis

from app.core.config import settings
from app.core.redis import create_redis_client


def test_redis_client_uses_bounded_blocking_pool():
    client = create_redis_client("redis://localhost:6379/0")

    assert isinstance(client.connection_pool, aioredis.BlockingConnectionPool)
    assert client.connection_pool.max_connections == settings.REDIS_MAX_CONNECTIONS
