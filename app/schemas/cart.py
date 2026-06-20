from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from schemas.games.game import GameResponse


# CartItem schemas
class CartItemBase(BaseModel):
    """Базовая схема товара в корзине"""

    game_id: int = Field(..., gt=0, description="ID игры")
    quantity: int = Field(..., gt=0, le=100, description="Количество")


class CartItemCreate(CartItemBase):
    """Схема добавления товара в корзину"""

    pass


class CartItemUpdate(BaseModel):
    """Схема обновления товара в корзине"""

    quantity: int = Field(..., gt=0, le=100, description="Количество")


class CartItemResponse(BaseModel):
    """Схема ответа товара в корзине"""

    id: int
    cart_id: int
    game_id: int
    quantity: int
    price_at_add: Decimal
    subtotal: Decimal
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CartItemWithGameResponse(CartItemResponse):
    """Схема товара в корзине с информацией об игре"""

    game: GameResponse
    model_config = ConfigDict(from_attributes=True)


# Cart schemas
class CartResponse(BaseModel):
    """Схема ответа корзины"""

    id: int
    user_id: int | None
    session_id: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CartWithItemsResponse(CartResponse):
    """Схема корзины с товарами"""

    items: list[CartItemWithGameResponse] = []
    total_amount: Decimal
    total_items: int

    model_config = ConfigDict(from_attributes=True)


class CartSummary(BaseModel):
    """Сводка по корзине"""

    total_items: int
    total_amount: Decimal
    items_count: int  # Количество уникальных товаров
