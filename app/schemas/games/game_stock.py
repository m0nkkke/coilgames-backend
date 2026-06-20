from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from schemas.store import StoreShortResponse


# Base schemas
class GameStockBase(BaseModel):
    """Базовая схема остатков"""

    store_id: int = Field(..., gt=0, description="ID магазина")
    quantity: int = Field(..., ge=0, description="Количество на складе")


# Create schemas
class GameStockCreate(GameStockBase):
    """Схема для создания остатка (при создании игры)"""

    pass


class GameStockUpdate(BaseModel):
    """Схема для обновления остатка"""

    quantity: int = Field(..., ge=0, description="Новое количество")


class GameStockAdjust(BaseModel):
    """Схема для корректировки остатка (приход/списание)"""

    quantity_change: int = Field(..., description="Изменение количества (+10, -5)")
    reason: str | None = Field(None, description="Причина корректировки")


# Response schemas
class GameStockResponse(BaseModel):
    """Схема ответа остатка"""

    id: int
    game_id: int
    store_id: int
    quantity: int
    reserved: int
    available: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GameStockWithStoreResponse(GameStockResponse):
    """Схема остатка с информацией о магазине"""

    store: StoreShortResponse

    model_config = ConfigDict(from_attributes=True)


class GameStockListResponse(BaseModel):
    """Схема списка остатков"""

    stocks: list[GameStockWithStoreResponse]
    total_quantity: int
    total_available: int


class StoreStockSummary(BaseModel):
    """Сводка по складу магазина"""

    store_id: int
    store_name: str
    total_games: int  # Количество уникальных игр
    total_quantity: int  # Общее количество товаров
    total_reserved: int  # Зарезервировано
