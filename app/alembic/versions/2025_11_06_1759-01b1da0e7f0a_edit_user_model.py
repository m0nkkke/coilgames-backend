"""edit user model

Revision ID: 01b1da0e7f0a
Revises: 68e0534f8de6
Create Date: 2025-11-06 17:59:44.416079

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "01b1da0e7f0a"
down_revision: str | Sequence[str] | None = "68e0534f8de6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column("users", "login", existing_type=sa.VARCHAR(length=150), nullable=False)
    op.alter_column(
        "users",
        "display_name",
        existing_type=sa.VARCHAR(length=200),
        nullable=False,
    )
    op.alter_column("users", "birthday_date", existing_type=sa.DATE(), nullable=False)
    op.alter_column("users", "gender", existing_type=sa.VARCHAR(length=25), nullable=False)
    op.alter_column(
        "users",
        "is_email_newsletter",
        existing_type=sa.BOOLEAN(),
        nullable=False,
    )
    op.alter_column("users", "level", existing_type=sa.INTEGER(), nullable=False)
    op.alter_column("users", "level_experience", existing_type=sa.INTEGER(), nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column("users", "level_experience", existing_type=sa.INTEGER(), nullable=True)
    op.alter_column("users", "level", existing_type=sa.INTEGER(), nullable=True)
    op.alter_column(
        "users",
        "is_email_newsletter",
        existing_type=sa.BOOLEAN(),
        nullable=True,
    )
    op.alter_column("users", "gender", existing_type=sa.VARCHAR(length=25), nullable=True)
    op.alter_column("users", "birthday_date", existing_type=sa.DATE(), nullable=True)
    op.alter_column(
        "users",
        "display_name",
        existing_type=sa.VARCHAR(length=200),
        nullable=True,
    )
    op.alter_column("users", "login", existing_type=sa.VARCHAR(length=150), nullable=True)
