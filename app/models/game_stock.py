# models/game_stock.py
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from db.base import Base
from sqlalchemy import DateTime, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from models.game import Game
    from models.store import Store


class GameStock(Base):
    """Остатки игры по магазинам"""

    __tablename__ = "game_stocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # Связи
    game_id: Mapped[int] = mapped_column(Integer, ForeignKey("games.id", ondelete="CASCADE"), nullable=False, index=True)
    store_id: Mapped[int] = mapped_column(Integer, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True)

    # Остатки
    quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reserved: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # Зарезервировано в заказах

    # Временные метки
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    game: Mapped[Game] = relationship("Game", back_populates="stocks")
    store: Mapped[Store] = relationship("Store", lazy="selectin")

    # Уникальность: одна игра не может быть дважды в одном магазине
    __table_args__ = (UniqueConstraint("game_id", "store_id", name="uq_game_stock"),)

    def __repr__(self):
        return f"<GameStock(game_id={self.game_id}, store_id={self.store_id}, quantity={self.quantity})>"

    @property
    def available(self) -> int:
        """Доступное количество = общее - зарезервированное"""
        return max(0, self.quantity - self.reserved)
