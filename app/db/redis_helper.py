from collections.abc import AsyncGenerator

import redis.asyncio as aioredis
from core.config import settings


class RedisHelper:
    def __init__(self):
        self._pool: aioredis.ConnectionPool | None = None
        self._client: aioredis.Redis | None = None

    def create_pool(self) -> None:
        self._pool = aioredis.ConnectionPool.from_url(
            settings.redis.url,
            max_connections=20,
            decode_responses=True,
        )
        self._client = aioredis.Redis(connection_pool=self._pool)

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
        if self._pool:
            await self._pool.aclose()

    @property
    def client(self) -> aioredis.Redis:
        if self._client is None:
            raise RuntimeError("Redis not initialized. Call create_pool() first.")
        return self._client

    async def get_client(self) -> AsyncGenerator[aioredis.Redis]:
        yield self.client


redis_helper = RedisHelper()
