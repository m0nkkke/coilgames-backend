from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.game import Game
    from models.user import User


class GameQuestion(Base):
    """Модель вопроса об игре (Q&A секция)"""

    question_id: Mapped[int] = mapped_column("question_id", Integer, primary_key=True, index=True)
    game_id: Mapped[int] = mapped_column(Integer, ForeignKey("games.id", ondelete="CASCADE"), nullable=False, index=True)

    # Для древовидной структуры (вопрос -> ответ -> ответ на ответ)
    parent_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("game_questions.question_id", ondelete="CASCADE"), nullable=True, index=True
    )

    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    content: Mapped[str | None] = mapped_column(Text)
    content_type: Mapped[str | None] = mapped_column(String(100))  # "question", "answer"
    author_name: Mapped[str | None] = mapped_column(String(200))  # для анонимных

    is_published: Mapped[bool] = mapped_column(Boolean, default=False)  # модерация
    is_official: Mapped[bool] = mapped_column(Boolean, default=False)  # официальный ответ

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    game: Mapped[Game] = relationship("Game", back_populates="questions")

    user: Mapped[User | None] = relationship("User", foreign_keys=[user_id])

    # Самосвязь для древовидной структуры
    parent: Mapped[GameQuestion | None] = relationship("GameQuestion", remote_side=[question_id], back_populates="replies")

    replies: Mapped[list[GameQuestion]] = relationship("GameQuestion", back_populates="parent", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<GameQuestion(id={self.question_id}, game_id={self.game_id}, content_type='{self.content_type}')>"
