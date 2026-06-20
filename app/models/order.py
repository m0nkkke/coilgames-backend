from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.order_item import OrderItem
    from models.store import Store
    from models.user import User


class OrderStatus(str, Enum):
    """Статусы заказа"""

    PENDING = "pending"  # Ожидает подтверждения
    CONFIRMED = "confirmed"  # Подтвержден, готовится
    READY = "ready"  # Готов к выдаче
    COMPLETED = "completed"  # Выдан и оплачен
    CANCELLED = "cancelled"  # Отменен


class Order(Base):
    """Модель заказа"""

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Номер заказа для клиента (например: СG-2022-00123)
    order_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)

    # Связи
    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    store_id: Mapped[int] = mapped_column(Integer, ForeignKey("stores.id", ondelete="RESTRICT"), nullable=False, index=True)

    # Статус
    status: Mapped[OrderStatus] = mapped_column(
        SQLEnum(OrderStatus, name="order_status"), default=OrderStatus.PENDING, nullable=False, index=True
    )

    # Суммы
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)  # Сумма товаров
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)  # Итого
    discount_percent: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True, default=None, comment="Процент скидки уровня, если применялась"
    )
    discount_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True, default=None, comment="Сумма скидки уровня"
    )

    # Контактная информация покупателя
    customer_name: Mapped[str] = mapped_column(String(200), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(50), nullable=False)
    customer_email: Mapped[str | None] = mapped_column(String(320))

    # Комментарий к заказу
    customer_comment: Mapped[str | None] = mapped_column(Text)

    # Комментарий администратора
    admin_comment: Mapped[str | None] = mapped_column(Text)

    # Метаданные
    order_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)

    # Временные метки
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ready_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Relationships
    user: Mapped[User | None] = relationship("User", foreign_keys=[user_id])
    store: Mapped[Store] = relationship("Store")
    items: Mapped[list[OrderItem]] = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Order(id={self.id}, order_number='{self.order_number}', status='{self.status}')>"

    @property
    def total_items(self) -> int:
        """Общее количество товаров в заказе"""
        return sum(item.quantity for item in self.items)
