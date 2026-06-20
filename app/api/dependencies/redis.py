from typing import Annotated

import redis.asyncio as aioredis
from db.redis_helper import redis_helper
from fastapi import Depends


async def get_redis() -> aioredis.Redis:
    async for client in redis_helper.get_client():
        yield client


RedisDep = Annotated[aioredis.Redis, Depends(get_redis)]
