from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from db.base import Base
from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

if TYPE_CHECKING:
    from models.game import Game
    from models.game_file import GameFile


class GameFileChunk(Base):
    """
    Чанк (фрагмент) текста из файла правил игры.
    Используется для RAG-поиска при ответах на вопросы по правилам.
    """

    __tablename__ = "game_file_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    file_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("game_files.file_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    game_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Денормализовано для быстрого поиска без JOIN",
    )

    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Порядковый номер чанка в документе",
    )
    chunk_title: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Заголовок раздела, если удалось извлечь",
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[Vector | None] = mapped_column(Vector(768), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    file: Mapped[GameFile] = relationship("GameFile", back_populates="chunks")
    game: Mapped[Game] = relationship("Game", back_populates="file_chunks")

    __table_args__ = (
        # Составной индекс для чтения чанков игры в нужном порядке
        Index("ix_game_file_chunks_game_id_chunk_index", "game_id", "chunk_index"),
        # HNSW индекс создаётся через миграцию (SQLAlchemy не поддерживает нативно)
    )

    def __repr__(self) -> str:
        return (
            f"<GameFileChunk(id={self.id}, file_id={self.file_id}, chunk_index={self.chunk_index}, title='{self.chunk_title}')>"
        )
