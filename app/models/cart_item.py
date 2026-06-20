from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.cart import Cart
    from models.game import Game


class CartItem(Base):
    """Модель товара в корзине"""

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Связи
    cart_id: Mapped[int] = mapped_column(Integer, ForeignKey("carts.id", ondelete="CASCADE"), nullable=False, index=True)
    game_id: Mapped[int] = mapped_column(Integer, ForeignKey("games.id", ondelete="CASCADE"), nullable=False, index=True)

    # Количество
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Цена на момент добавления в корзину
    price_at_add: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    # Временные метки
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    cart: Mapped[Cart] = relationship("Cart", back_populates="items")
    game: Mapped[Game] = relationship("Game")

    # Один товар не может быть дважды в одной корзине
    __table_args__ = (UniqueConstraint("cart_id", "game_id", name="uq_cart_item"),)

    def __repr__(self):
        return f"<CartItem(id={self.id}, cart_id={self.cart_id}, game_id={self.game_id}, quantity={self.quantity})>"

    @property
    def subtotal(self) -> Decimal:
        """Сумма по позиции"""
        return self.price_at_add * self.quantity
