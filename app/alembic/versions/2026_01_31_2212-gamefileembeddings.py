"""Add pgvector extension and game_embeddings table

Revision ID: add_game_embeddings
Revises: 925e7fbb6b2e
Create Date: 2026-01-31 22:12

"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision = "add_game_embeddings"
down_revision = "925e7fbb6b2e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Включаем расширение pgvector
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Создаем таблицу game_embeddings
    op.create_table(
        "game_embeddings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("embedding", Vector(768), nullable=True),
        sa.Column("model_version", sa.String(64), nullable=False, server_default="all-MiniLM-L6-v2"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["game_id"], ["games.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("game_id"),
    )

    # Создаем индексы
    op.create_index("ix_game_embeddings_id", "game_embeddings", ["id"])
    op.create_index("ix_game_embeddings_game_id", "game_embeddings", ["game_id"])

    # Создаем HNSW индекс для векторного поиска
    # HNSW обеспечивает лучшую производительность для поиска ближайших соседей
    op.execute("""
        CREATE INDEX ix_game_embeddings_embedding_hnsw 
        ON game_embeddings 
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)


def downgrade() -> None:
    # Удаляем индексы
    op.execute("DROP INDEX IF EXISTS ix_game_embeddings_embedding_hnsw")
    op.drop_index("ix_game_embeddings_game_id", table_name="game_embeddings")
    op.drop_index("ix_game_embeddings_id", table_name="game_embeddings")

    # Удаляем таблицу
    op.drop_table("game_embeddings")

    # Не удаляем расширение vector, т.к. оно может использоваться другими таблицами
    # Если нужно удалить: op.execute('DROP EXTENSION IF EXISTS vector')
