"""add likes system to review

Revision ID: 244cb2ca0572
Revises: 25c6d4428c41
Create Date: 2025-11-23 13:25:33.697668

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "244cb2ca0572"
down_revision: str | Sequence[str] | None = "25c6d4428c41"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "review_reactions",
        sa.Column("reaction_id", sa.Integer(), nullable=False),
        sa.Column("review_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("is_like", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["game_reviews.review_id"],
            name=op.f("fk_review_reactions_review_id_game_reviews"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_review_reactions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("reaction_id", name=op.f("pk_review_reactions")),
        sa.UniqueConstraint("review_id", "user_id", name="uq_review_user_reaction"),
    )
    op.create_index(
        op.f("ix_review_reactions_reaction_id"),
        "review_reactions",
        ["reaction_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_review_reactions_review_id"),
        "review_reactions",
        ["review_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_review_reactions_user_id"),
        "review_reactions",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_review_reactions_user_id"), table_name="review_reactions")
    op.drop_index(op.f("ix_review_reactions_review_id"), table_name="review_reactions")
    op.drop_index(op.f("ix_review_reactions_reaction_id"), table_name="review_reactions")
    op.drop_table("review_reactions")
