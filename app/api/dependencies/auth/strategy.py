import redis.asyncio as aioredis
from core.config import settings
from db.redis_helper import redis_helper
from fastapi_users.authentication.strategy.base import Strategy
from models.types import UserIdType
from models.user import User


class RedisStrategy(Strategy[User, UserIdType]):
    def __init__(self, redis: aioredis.Redis, lifetime_seconds: int):
        self.redis = redis
        self.lifetime_seconds = lifetime_seconds

    async def read_token(
        self,
        token: str | None,
        user_manager,
    ) -> User | None:
        if not token:
            return None

        user_id = await self.redis.get(f"token:{token}")
        if not user_id:
            return None

        try:
            user = await user_manager.get(int(user_id))
            return user if user.is_active else None
        except Exception:
            return None

    async def write_token(self, user: User) -> str:
        import secrets

        token = secrets.token_urlsafe(32)
        await self.redis.setex(
            f"token:{token}",
            self.lifetime_seconds,
            str(user.id),
        )
        return token

    async def destroy_token(self, token: str, user: User) -> None:
        await self.redis.delete(f"token:{token}")


def get_redis_strategy() -> RedisStrategy:
    return RedisStrategy(
        redis=redis_helper.client,
        lifetime_seconds=settings.access_token.lifetime_seconds,
    )
