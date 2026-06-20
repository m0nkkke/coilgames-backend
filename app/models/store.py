from __future__ import annotations

from datetime import datetime

from db.base import Base
from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column


class Store(Base):
    """Модель магазина для самовывоза"""

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Основная информация
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)

    # Адрес
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    postal_code: Mapped[str | None] = mapped_column(String(20))

    # Координаты для карты
    latitude: Mapped[float | None] = mapped_column()
    longitude: Mapped[float | None] = mapped_column()

    # Контакты
    phone: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(320))

    # Описание и инструкции
    description: Mapped[str | None] = mapped_column(Text)
    pickup_instructions: Mapped[str | None] = mapped_column(Text)  # Как забрать заказ

    # Время работы
    working_hours: Mapped[dict] = mapped_column(JSONB, default=dict)  # {"mon": "9:00-21:00", ...}

    # Статус
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_pickup_available: Mapped[bool] = mapped_column(Boolean, default=True)

    # Метаданные
    store_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)

    # Временные метки
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Store(id={self.id}, name='{self.name}', city='{self.city}')>"
