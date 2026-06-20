"""rebuild hnsw index with ef_construction 128

Revision ID: rebuild_hnsw_index
Revises: add_fts_to_games
"""

from alembic import op

revision = "rebuild_hnsw_index"
down_revision = "add_fts_to_games"


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_game_embeddings_embedding_hnsw")
    op.execute("""
        CREATE INDEX ix_game_embeddings_hnsw
        ON game_embeddings
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 128)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_game_embeddings_hnsw")
    op.execute("""
        CREATE INDEX ix_game_embeddings_embedding_hnsw
        ON game_embeddings
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)
