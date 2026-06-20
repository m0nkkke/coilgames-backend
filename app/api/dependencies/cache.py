from typing import Annotated

import redis.asyncio as aioredis
from api.dependencies.redis import get_redis
from fastapi import Depends
from services.cache_service import GameCacheService


def get_game_cache(
    redis: Annotated[aioredis.Redis, Depends(get_redis)],
) -> GameCacheService:
    return GameCacheService(redis)


GameCacheDep = Annotated[GameCacheService, Depends(get_game_cache)]
