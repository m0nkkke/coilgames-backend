from __future__ import annotations

from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.game import Game


class Tag(Base):
    """Модель тега для игр"""

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    slug: Mapped[str | None] = mapped_column(String(200), unique=True, index=True)

    # Relationships
    games: Mapped[list[Game]] = relationship(secondary="game_tags", back_populates="tags", lazy="selectin")

    def __repr__(self):
        return f"<Tag(id={self.id}, name='{self.name}', slug='{self.slug}')>"
