from __future__ import annotations

from datetime import datetime
from enum import Enum

from db.base import Base
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship


class ImageEntityType(str, Enum):
    """Типы сущностей для полиморфной связи с изображениями"""

    game = "game"
    review = "review"
    user = "user"


class Image(Base):
    """Универсальная модель изображений с полиморфным подходом"""

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Полиморфная связь
    entity_type: Mapped[ImageEntityType] = mapped_column(
        SQLEnum(ImageEntityType, name="image_entity_type"), nullable=False, index=True
    )
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    # Информация об изображении
    url: Mapped[str] = mapped_column(Text, nullable=False)  # URL в S3
    alt_text: Mapped[str | None] = mapped_column(String(500))
    file_size: Mapped[int | None] = mapped_column(Integer)  # в байтах
    mime_type: Mapped[str | None] = mapped_column(String(100))

    # Порядок и приоритет
    weight: Mapped[float] = mapped_column(Numeric(6, 3), default=0)  # для сортировки
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)  # главное фото

    # Временные метки
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    upload_file = None

    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    uploader = relationship("User", backref="uploaded_images", lazy="joined")

    def __repr__(self):
        return f"<Image(id={self.id}, entity_type='{self.entity_type}', entity_id={self.entity_id})>"
