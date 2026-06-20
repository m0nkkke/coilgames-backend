from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

if TYPE_CHECKING:
    from models.game import Game
    from models.game_file_chunk import GameFileChunk


class GameFile(Base):
    """Модель файлов игры (инструкции, правила и т.д.)"""

    file_id: Mapped[int] = mapped_column("file_id", Integer, primary_key=True, index=True)
    game_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    file_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "manual", "rules", "reference", "quick_guide", etc

    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    s3_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    upload_file = None

    # ------------------------------------------------------------------
    # Поля индексации для RAG
    # ------------------------------------------------------------------
    is_indexed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="True если текст извлечён и чанки созданы",
    )
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    extracted_text_length: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Длина извлечённого текста. NULL — не индексировался, 0 — скан без текста",
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    game: Mapped[Game] = relationship("Game", back_populates="files")
    chunks: Mapped[list[GameFileChunk]] = relationship(
        "GameFileChunk",
        back_populates="file",
        cascade="all, delete-orphan",
    )

    @property
    def is_rules_file(self) -> bool:
        """Является ли файл файлом правил (подходит для индексации)."""
        return self.file_type in ("rules", "manual", "quick_guide")

    @property
    def needs_ocr(self) -> bool:
        """Вернёт True если текст не был извлечён — нужен OCR/Gemini Vision."""
        return self.extracted_text_length == 0

    def __repr__(self) -> str:
        return f"<GameFile(id={self.file_id}, game_id={self.game_id}, filename='{self.filename}', indexed={self.is_indexed})>"
