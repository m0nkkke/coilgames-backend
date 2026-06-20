from datetime import datetime

from db.base import Base
from models.game import Game
from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship


class GameEmbedding(Base):
    """Модель для хранения векторных представлений игр"""

    __tablename__ = "game_embeddings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    game_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("games.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )

    # paraphrase-multilingual-mpnet-base-v2 (размерность 768)
    embedding: Mapped[Vector | None] = mapped_column(Vector(768))

    # Версия модели для отслеживания изменений
    model_version: Mapped[str] = mapped_column(String(64), default="paraphrase-multilingual-mpnet-base-v2", nullable=False)

    # Временные метки
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship к игре
    game: Mapped["Game"] = relationship("Game", backref="embedding", lazy="joined")

    # Индексы для векторного поиска
    __table_args__ = (
        # HNSW индекс для быстрого поиска ближайших соседей
        Index(
            "ix_game_embeddings_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        # IVFFlat индекс альтернатива
        # Index(
        #     'ix_game_embeddings_embedding_ivfflat',
        #     'embedding',
        #     postgresql_using='ivfflat',
        #     postgresql_with={'lists': 100},
        #     postgresql_ops={'embedding': 'vector_cosine_ops'}
        # ),
    )

    def __repr__(self):
        return f"<GameEmbedding(game_id={self.game_id}, model={self.model_version})>"
