from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.game import Game
    from models.image import Image
    from models.review_reaction import ReviewReaction
    from models.user import User


class GameReview(Base):
    """Модель отзыва на игру"""

    __tablename__ = "game_reviews"

    review_id: Mapped[int] = mapped_column("review_id", Integer, primary_key=True, index=True)
    game_id: Mapped[int] = mapped_column(Integer, ForeignKey("games.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    rating: Mapped[int | None] = mapped_column(SmallInteger)
    title: Mapped[str | None] = mapped_column(String(300))
    content: Mapped[str | None] = mapped_column(Text)
    author_name: Mapped[str | None] = mapped_column(String(200))

    is_approved: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    game: Mapped[Game] = relationship("Game", back_populates="reviews", lazy="selectin")
    user: Mapped[User | None] = relationship("User", foreign_keys=[user_id], lazy="selectin")

    images: Mapped[list[Image]] = relationship(
        "Image",
        primaryjoin="and_(foreign(Image.entity_id) == GameReview.review_id, Image.entity_type == 'review')",
        viewonly=True,
        order_by="Image.is_primary.desc(), Image.weight.asc()",
    )

    reactions: Mapped[list[ReviewReaction]] = relationship(
        "ReviewReaction", back_populates="review", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<GameReview(id={self.review_id}, game_id={self.game_id}, rating={self.rating})>"
