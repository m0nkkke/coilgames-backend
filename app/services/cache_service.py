import hashlib
import json
from datetime import datetime
from decimal import Decimal
from typing import Any

import redis.asyncio as aioredis
from core.config import settings


def _default_serializer(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


class GameCacheService:
    # Префиксы ключей
    CATALOG_PREFIX = "games:catalog:"
    GAME_PREFIX = "games:item:"
    FEATURED_KEY = "games:featured"
    NEW_GAMES_KEY = "games:new"
    PUBLISHERS_KEY = "games:publishers"

    def __init__(self, redis: aioredis.Redis):
        self.redis = redis
        self.catalog_ttl = settings.redis.CATALOG_CACHE_TTL  # 300 сек

    #  Ключи

    def _catalog_key(self, page: int, page_size: int, filters_dict: dict) -> str:
        """Уникальный ключ для страницы каталога с фильтрами"""
        filters_str = json.dumps(filters_dict, sort_keys=True, default=_default_serializer)
        filters_hash = hashlib.md5(filters_str.encode()).hexdigest()
        return f"{self.CATALOG_PREFIX}{page}:{page_size}:{filters_hash}"

    def _game_key(self, game_id: int) -> str:
        return f"{self.GAME_PREFIX}{game_id}"

    #  Каталог

    async def get_catalog(self, page: int, page_size: int, filters_dict: dict) -> dict | None:
        key = self._catalog_key(page, page_size, filters_dict)
        data = await self.redis.get(key)
        return json.loads(data) if data else None

    async def set_catalog(self, page: int, page_size: int, filters_dict: dict, value: dict) -> None:
        key = self._catalog_key(page, page_size, filters_dict)
        await self.redis.setex(
            key,
            self.catalog_ttl,
            json.dumps(value, default=_default_serializer),
        )

    #  Отдельная игра

    async def get_game(self, game_id: int) -> dict | None:
        data = await self.redis.get(self._game_key(game_id))
        return json.loads(data) if data else None

    async def set_game(self, game_id: int, value: dict) -> None:
        await self.redis.setex(
            self._game_key(game_id),
            self.catalog_ttl,
            json.dumps(value, default=_default_serializer),
        )

    #  Featured / New / Publishers

    async def get_featured(self) -> list | None:
        data = await self.redis.get(self.FEATURED_KEY)
        return json.loads(data) if data else None

    async def set_featured(self, value: list) -> None:
        await self.redis.setex(
            self.FEATURED_KEY,
            self.catalog_ttl,
            json.dumps(value, default=_default_serializer),
        )

    async def get_new_games(self) -> list | None:
        data = await self.redis.get(self.NEW_GAMES_KEY)
        return json.loads(data) if data else None

    async def set_new_games(self, value: list) -> None:
        await self.redis.setex(
            self.NEW_GAMES_KEY,
            self.catalog_ttl,
            json.dumps(value, default=_default_serializer),
        )

    async def get_publishers(self) -> dict | None:
        data = await self.redis.get(self.PUBLISHERS_KEY)
        return json.loads(data) if data else None

    async def set_publishers(self, value: dict) -> None:
        await self.redis.setex(
            self.PUBLISHERS_KEY,
            self.catalog_ttl,
            json.dumps(value, default=_default_serializer),
        )

    #  Инвалидация

    async def invalidate_game(self, game_id: int) -> None:
        """Вызывать при update/delete конкретной игры"""
        await self.redis.delete(self._game_key(game_id))

    async def invalidate_catalog(self) -> None:
        """Вызывать при create/update/delete — сбрасывает весь каталог"""
        keys = await self.redis.keys(f"{self.CATALOG_PREFIX}*")
        if keys:
            await self.redis.delete(*keys)
        # Сброс и листинги
        await self.redis.delete(self.FEATURED_KEY, self.NEW_GAMES_KEY, self.PUBLISHERS_KEY)

    # Префиксы для AI
    AI_RULES_PREFIX = "ai:rules:"
    AI_FIRST_MOVE_PREFIX = "ai:first_move:"

    def _rules_key(self, game_id: int, question: str) -> str:
        question_hash = hashlib.md5(question.lower().strip().encode()).hexdigest()
        return f"{self.AI_RULES_PREFIX}{game_id}:{question_hash}"

    def _first_move_key(self, game_id: int) -> str:
        return f"{self.AI_FIRST_MOVE_PREFIX}{game_id}"

    async def get_rules(self, game_id: int, question: str) -> str | None:
        data = await self.redis.get(self._rules_key(game_id, question))
        return json.loads(data) if data else None

    async def set_rules(self, game_id: int, question: str, text: str) -> None:
        await self.redis.setex(
            self._rules_key(game_id, question),
            settings.redis.AI_CACHE_TTL,  # 24 часа
            json.dumps(text),
        )

    async def get_first_move(self, game_id: int) -> str | None:
        data = await self.redis.get(self._first_move_key(game_id))
        return json.loads(data) if data else None

    async def set_first_move(self, game_id: int, text: str) -> None:
        await self.redis.setex(
            self._first_move_key(game_id),
            settings.redis.AI_CACHE_TTL,
            json.dumps(text),
        )

    async def invalidate_game_ai_cache(self, game_id: int) -> None:
        """Вызывать при обновлении файлов/чанков игры"""
        keys = await self.redis.keys(f"{self.AI_RULES_PREFIX}{game_id}:*")
        if keys:
            await self.redis.delete(*keys)
        await self.redis.delete(self._first_move_key(game_id))
