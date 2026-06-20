"""Add user_favorite_games table

Revision ID: add_user_favorite_games
Revises: game_file_chunks
Create Date: 2026-03-04 13:57
"""

import sqlalchemy as sa
from alembic import op

revision = "add_user_favorite_games"
down_revision = "game_file_chunks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_favorite_games",
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "game_id",
            sa.Integer(),
            sa.ForeignKey("games.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
    )

    op.create_index(
        "ix_user_favorite_games_user_id",
        "user_favorite_games",
        ["user_id"],
    )

    op.create_index(
        "ix_user_favorite_games_game_id",
        "user_favorite_games",
        ["game_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_user_favorite_games_game_id",
        table_name="user_favorite_games",
    )

    op.drop_index(
        "ix_user_favorite_games_user_id",
        table_name="user_favorite_games",
    )

    op.drop_table("user_favorite_games")
