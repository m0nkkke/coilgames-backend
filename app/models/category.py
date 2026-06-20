from __future__ import annotations

from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.game import Game


class Category(Base):
    """Модель категории игр"""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)

    # Самосвязь для иерархии категорий
    parent_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True)

    # Relationships
    parent: Mapped[Category | None] = relationship("Category", remote_side=[id], back_populates="children")

    children: Mapped[list[Category]] = relationship("Category", back_populates="parent", cascade="all, delete-orphan")

    games: Mapped[list[Game]] = relationship(secondary="game_categories", back_populates="categories", lazy="selectin")

    def __repr__(self):
        return f"<Category(id={self.id}, name='{self.name}', slug='{self.slug}')>"
