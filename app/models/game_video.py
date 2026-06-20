from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.game import Game


class GameVideo(Base):
    """Модель видео игры"""

    video_id: Mapped[int] = mapped_column("video_id", Integer, primary_key=True, index=True)
    game_id: Mapped[int] = mapped_column(Integer, ForeignKey("games.id", ondelete="CASCADE"), nullable=False, index=True)

    title: Mapped[str | None] = mapped_column(String(300))
    video_url: Mapped[str] = mapped_column(Text, nullable=False)
    video_platform: Mapped[str | None] = mapped_column(String(50))  # youtube, vimeo, etc
    thumbnail_url: Mapped[str | None] = mapped_column(Text)
    duration: Mapped[int | None] = mapped_column(Integer)  # в секундах

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    game: Mapped[Game] = relationship("Game", back_populates="videos")

    def __repr__(self):
        return f"<GameVideo(id={self.video_id}, game_id={self.game_id}, title='{self.title}')>"
