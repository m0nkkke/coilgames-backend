import time
from collections.abc import Callable

import redis.asyncio as aioredis
from db.redis_helper import redis_helper
from fastapi import HTTPException, Request, status


class RateLimiter:
    """
    Sliding window rate limiter на основе Redis.
    Ключ: rate:{endpoint}:{ip}
    """

    def __init__(self, max_requests: int, window_seconds: int, endpoint: str):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.endpoint = endpoint

    async def __call__(self, request: Request) -> None:
        ip = self._get_ip(request)
        key = f"rate:{self.endpoint}:{ip}"
        redis: aioredis.Redis = redis_helper.client

        now = int(time.time() * 1000)  # миллисекунды
        window_start = now - self.window_seconds * 1000

        pipe = redis.pipeline()
        # Удаление запросов старше окна
        pipe.zremrangebyscore(key, 0, window_start)
        # Подсчет запросов в окне
        pipe.zcard(key)
        # Добавление текущего запроса
        pipe.zadd(key, {str(now): now})
        # TTL ограничение для ключа
        pipe.expire(key, self.window_seconds * 2)
        results = await pipe.execute()

        current_count = results[1]

        if current_count >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error": "Too many requests",
                    "limit": self.max_requests,
                    "window_seconds": self.window_seconds,
                    "retry_after": self.window_seconds,
                },
                headers={"Retry-After": str(self.window_seconds)},
            )

    @staticmethod
    def _get_ip(request: Request) -> str:
        # Учесть proxy/nginx заголовки
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.client.host


def rate_limit(max_requests: int, window_seconds: int, endpoint: str) -> Callable:
    """Фабрика — возвращает Depends-совместимый лимитер"""
    return RateLimiter(
        max_requests=max_requests,
        window_seconds=window_seconds,
        endpoint=endpoint,
    )


# Лимиты
chat_rate_limit = rate_limit(
    max_requests=20,
    window_seconds=60,
    endpoint="chat",
)

login_rate_limit = rate_limit(
    max_requests=10,
    window_seconds=300,  # 10 попыток за 5 минут
    endpoint="login",
)
