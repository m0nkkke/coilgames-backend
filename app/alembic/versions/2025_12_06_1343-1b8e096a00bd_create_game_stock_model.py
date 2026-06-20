"""create game stock model

Revision ID: 1b8e096a00bd
Revises: dad8dbdc00a7
Create Date: 2025-12-06 13:43:13.534814

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "1b8e096a00bd"
down_revision: str | Sequence[str] | None = "dad8dbdc00a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "game_stocks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("game_id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("reserved", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name=op.f("fk_game_stocks_game_id_games"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_game_stocks_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_game_stocks")),
        sa.UniqueConstraint("game_id", "store_id", name="uq_game_stock"),
    )
    op.create_index(
        op.f("ix_game_stocks_game_id"),
        "game_stocks",
        ["game_id"],
        unique=False,
    )
    op.create_index(op.f("ix_game_stocks_id"), "game_stocks", ["id"], unique=False)
    op.create_index(
        op.f("ix_game_stocks_store_id"),
        "game_stocks",
        ["store_id"],
        unique=False,
    )
    op.drop_column("games", "stock_quantity")


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column(
        "games",
        sa.Column("stock_quantity", sa.INTEGER(), autoincrement=False, nullable=False),
    )
    op.drop_index(op.f("ix_game_stocks_store_id"), table_name="game_stocks")
    op.drop_index(op.f("ix_game_stocks_id"), table_name="game_stocks")
    op.drop_index(op.f("ix_game_stocks_game_id"), table_name="game_stocks")
    op.drop_table("game_stocks")
