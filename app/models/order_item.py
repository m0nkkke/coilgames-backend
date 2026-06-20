from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.game import Game
    from models.order import Order


class OrderItem(Base):
    """Модель товара в заказе"""

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Связи
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    game_id: Mapped[int] = mapped_column(Integer, ForeignKey("games.id", ondelete="RESTRICT"), nullable=False, index=True)

    # Снимок товара на момент заказа
    game_title: Mapped[str] = mapped_column(String(512), nullable=False)
    game_sku: Mapped[str] = mapped_column(String(64), nullable=True)

    # Количество и цена
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)  # Цена за единицу

    # Relationships
    order: Mapped[Order] = relationship("Order", back_populates="items")
    game: Mapped[Game] = relationship("Game")

    def __repr__(self):
        return f"<OrderItem(id={self.id}, order_id={self.order_id}, game_title='{self.game_title}')>"

    @property
    def subtotal(self) -> Decimal:
        """Сумма по позиции"""
        return self.price * self.quantity
