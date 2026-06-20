from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.game_review import GameReview
    from models.user import User


class ReviewReaction(Base):
    """Лайк или дизлайк к отзыву"""

    __tablename__ = "review_reactions"

    reaction_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    review_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("game_reviews.review_id", ondelete="CASCADE"), nullable=False, index=True
    )

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    is_like: Mapped[bool] = mapped_column(Boolean, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    review: Mapped[GameReview] = relationship("GameReview", back_populates="reactions")
    user: Mapped[User] = relationship("User")

    __table_args__ = (UniqueConstraint("review_id", "user_id", name="uq_review_user_reaction"),)
