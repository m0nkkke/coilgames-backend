"""Add game_file_chunks table and indexing fields to game_files

Revision ID: game_file_chunks
Revises: add_game_embeddings
Create Date: 2026-02-01 00:01
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision = "game_file_chunks"
down_revision = "add_game_embeddings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- Добавляем поля в game_files ---
    op.add_column(
        "game_files",
        sa.Column(
            "is_indexed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    op.add_column(
        "game_files",
        sa.Column(
            "indexed_at",
            sa.DateTime(),
            nullable=True,
        ),
    )

    op.add_column(
        "game_files",
        sa.Column(
            "extracted_text_length",
            sa.Integer(),
            nullable=True,
            comment=("Длина извлечённого текста в символах. NULL — ещё не индексировался, 0 — текст не извлечён (скан)"),
        ),
    )

    # --- Создание таблицы чанков ---
    op.create_table(
        "game_file_chunks",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "file_id",
            sa.Integer(),
            sa.ForeignKey("game_files.file_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "game_id",
            sa.Integer(),
            sa.ForeignKey("games.id", ondelete="CASCADE"),
            nullable=False,
            comment="Денормализовано для быстрого поиска без JOIN",
        ),
        sa.Column(
            "chunk_index",
            sa.Integer(),
            nullable=False,
            comment="Порядковый номер чанка в документе",
        ),
        sa.Column(
            "chunk_title",
            sa.String(255),
            nullable=True,
            comment="Заголовок раздела, если удалось извлечь",
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(768), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    # --- Индексы ---
    op.create_index(
        "ix_game_file_chunks_file_id",
        "game_file_chunks",
        ["file_id"],
    )

    op.create_index(
        "ix_game_file_chunks_game_id",
        "game_file_chunks",
        ["game_id"],
    )

    op.create_index(
        "ix_game_file_chunks_game_id_chunk_index",
        "game_file_chunks",
        ["game_id", "chunk_index"],
    )

    # HNSW индекс для pgvector
    op.execute(
        """
        CREATE INDEX ix_game_file_chunks_embedding_hnsw
        ON game_file_chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
        """
    )


def downgrade() -> None:
    # Удаляем HNSW индекс
    op.execute("DROP INDEX IF EXISTS ix_game_file_chunks_embedding_hnsw")

    # Удаляем обычные индексы
    op.drop_index(
        "ix_game_file_chunks_game_id_chunk_index",
        table_name="game_file_chunks",
    )

    op.drop_index(
        "ix_game_file_chunks_game_id",
        table_name="game_file_chunks",
    )

    op.drop_index(
        "ix_game_file_chunks_file_id",
        table_name="game_file_chunks",
    )

    # Удаляем таблицу
    op.drop_table("game_file_chunks")

    # Удаляем добавленные поля
    op.drop_column("game_files", "extracted_text_length")
    op.drop_column("game_files", "indexed_at")
    op.drop_column("game_files", "is_indexed")
