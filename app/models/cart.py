from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.cart_item import CartItem
    from models.user import User


class Cart(Base):
    """Модель корзины пользователя"""

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Привязка к пользователю
    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)

    # Для анонимных пользователей
    session_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)

    # Временные метки
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user: Mapped[User | None] = relationship("User", foreign_keys=[user_id])

    items: Mapped[list[CartItem]] = relationship("CartItem", back_populates="cart", cascade="all, delete-orphan")

    # Ограничение: либо user_id, либо session_id
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_cart_user_id"),
        UniqueConstraint("session_id", name="uq_cart_session_id"),
    )

    def __repr__(self):
        return f"<Cart(id={self.id}, user_id={self.user_id}, session_id='{self.session_id}')>"

    @property
    def total_amount(self) -> Decimal:
        """Общая сумма корзины"""
        return sum(item.subtotal for item in self.items)

    @property
    def total_items(self) -> int:
        """Общее количество товаров"""
        return sum(item.quantity for item in self.items)
