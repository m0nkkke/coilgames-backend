from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from db.base import Base
from models.associations import game_categories, game_tags
from sqlalchemy import Boolean, DateTime, Integer, Numeric, String, Text, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.category import Category
    from models.game_file import GameFile
    from models.game_file_chunk import GameFileChunk
    from models.game_question import GameQuestion
    from models.game_review import GameReview
    from models.game_stock import GameStock
    from models.game_video import GameVideo
    from models.image import Image
    from models.tag import Tag


class Game(Base):
    """Модель настольной игры"""

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Основная информация
    sku: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    slug: Mapped[str | None] = mapped_column(String(512), unique=True, index=True)
    short_description: Mapped[str | None] = mapped_column(String(1000))
    full_description: Mapped[str | None] = mapped_column(Text)

    # Цены и наличие
    base_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    is_on_sale: Mapped[bool | None] = mapped_column(Boolean, default=False)
    sale_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    # stock_quantity: Mapped[int] = mapped_column(Integer, default=0)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)

    # Рейтинги и отзывы
    average_rating: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=0)
    review_count: Mapped[int] = mapped_column(Integer, default=0)

    # Издательство
    publisher: Mapped[str | None] = mapped_column(String(150))
    isbn: Mapped[str | None] = mapped_column(String(20))

    # Характеристики игры
    min_players: Mapped[int | None] = mapped_column(Integer)
    max_players: Mapped[int | None] = mapped_column(Integer)
    average_time_playing: Mapped[int | None] = mapped_column(Integer)  # в минутах
    is_for_kids: Mapped[bool] = mapped_column(Boolean, default=False)
    difficulty_level: Mapped[int | None] = mapped_column(Integer)  # 1-5

    # Метаданные
    game_metadata: Mapped[dict] = mapped_column(JSONB, default=dict)

    # Временные метки
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    categories: Mapped[list[Category]] = relationship(
        secondary=game_categories,
        back_populates="games",
    )
    tags: Mapped[list[Tag]] = relationship(
        secondary=game_tags,
        back_populates="games",
    )
    images: Mapped[list[Image]] = relationship(
        "Image",
        primaryjoin="and_(foreign(Image.entity_id) == Game.id, Image.entity_type == 'game')",
        viewonly=True,
        order_by="Image.is_primary.desc(), Image.weight.asc()",
    )
    videos: Mapped[list[GameVideo]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
    )
    files: Mapped[list[GameFile]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
    )
    file_chunks: Mapped[list[GameFileChunk]] = relationship(
        "GameFileChunk",
        back_populates="game",
        cascade="all, delete-orphan",
    )
    reviews: Mapped[list[GameReview]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
    )
    questions: Mapped[list[GameQuestion]] = relationship(
        back_populates="game",
        cascade="all, delete-orphan",
    )
    stocks: Mapped[list[GameStock]] = relationship(
        "GameStock",
        back_populates="game",
        cascade="all, delete-orphan",
    )

    def __str__(self):
        return self.title

    def __repr__(self):
        return f"<Game(id={self.id}, title='{self.title}', sku='{self.sku}')>"

    @property
    def current_price(self) -> Decimal | None:
        """Возвращает актуальную цену"""
        if self.is_on_sale and self.sale_price:
            return self.sale_price
        return self.base_price

    @property
    def total_stock(self) -> int:
        """Общее количество на всех складах"""
        return sum(stock.quantity for stock in self.stocks)

    @property
    def total_available(self) -> int:
        """Общее доступное количество"""
        return sum(stock.available for stock in self.stocks)

    async def get_images(self, db: AsyncSession) -> list[Image]:
        """Получить все изображения игры через полиморфную связь"""
        from models.image import Image, ImageEntityType

        stmt = (
            select(Image)
            .where(Image.entity_type == ImageEntityType.game, Image.entity_id == self.id)
            .order_by(Image.is_primary.desc(), Image.weight.asc())
        )

        result = await db.execute(stmt)
        return result.scalars().all()

    async def get_primary_image(self, db: AsyncSession) -> Image | None:
        """Получить главное изображение игры"""
        from models.image import Image, ImageEntityType

        stmt = (
            select(Image)
            .where(Image.entity_type == ImageEntityType.game, Image.entity_id == self.id, Image.is_primary == True)
            .limit(1)
        )

        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_stock_by_store(self, db: AsyncSession, store_id: int) -> GameStock | None:
        """Получить остаток в конкретном магазине"""
        from models.game_stock import GameStock

        stmt = select(GameStock).where(GameStock.game_id == self.id, GameStock.store_id == store_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()
