"""Add level system fields: discount_used_at to users, discount fields to orders

Revision ID: add_level_discount_system
Revises: add_user_favorite_games
Create Date: 2026-03-04 14:34
"""

import sqlalchemy as sa
from alembic import op

revision = "add_level_discount_system"
down_revision = "add_user_favorite_games"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- users: поле для отслеживания использования месячной скидки ---
    op.add_column(
        "users",
        sa.Column(
            "discount_used_at",
            sa.TIMESTAMP(timezone=True),
            nullable=True,
        ),
    )

    # --- orders: процент и сумма скидки уровня ---
    op.add_column(
        "orders",
        sa.Column(
            "discount_percent",
            sa.Numeric(5, 2),
            nullable=True,
            comment="Процент скидки уровня, если применялась",
        ),
    )
    op.add_column(
        "orders",
        sa.Column(
            "discount_amount",
            sa.Numeric(10, 2),
            nullable=True,
            comment="Сумма скидки уровня",
        ),
    )


def downgrade() -> None:
    op.drop_column("orders", "discount_amount")
    op.drop_column("orders", "discount_percent")
    op.drop_column("users", "discount_used_at")
