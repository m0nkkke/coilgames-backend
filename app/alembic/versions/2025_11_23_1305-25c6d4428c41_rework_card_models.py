"""rework card models

Revision ID: 25c6d4428c41
Revises: 369311652438
Create Date: 2025-11-23 13:05:38.542356

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "25c6d4428c41"
down_revision: str | Sequence[str] | None = "369311652438"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_table("user_favorites")
    op.create_index(op.f("ix_game_files_file_id"), "game_files", ["file_id"], unique=False)
    op.create_index(
        op.f("ix_game_questions_question_id"),
        "game_questions",
        ["question_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_game_reviews_review_id"),
        "game_reviews",
        ["review_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_game_videos_video_id"),
        "game_videos",
        ["video_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_game_videos_video_id"), table_name="game_videos")
    op.drop_index(op.f("ix_game_reviews_review_id"), table_name="game_reviews")
    op.drop_index(op.f("ix_game_questions_question_id"), table_name="game_questions")
    op.drop_index(op.f("ix_game_files_file_id"), table_name="game_files")
    op.create_table(
        "user_favorites",
        sa.Column("user_id", sa.INTEGER(), autoincrement=False, nullable=True),
        sa.Column("game_id", sa.INTEGER(), autoincrement=False, nullable=True),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name=op.f("fk_user_favorites_game_id_games"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_favorites_user_id_users"),
        ),
    )
