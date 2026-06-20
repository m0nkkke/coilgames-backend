"""edit role system

Revision ID: fe01e8680a1c
Revises: 1b8e096a00bd
Create Date: 2025-12-06 22:12:38.864450

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "fe01e8680a1c"
down_revision: str | Sequence[str] | None = "1b8e096a00bd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column(
        "users",
        "role",
        existing_type=sa.VARCHAR(length=50),
        server_default=None,
        existing_nullable=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column(
        "users",
        "role",
        existing_type=sa.VARCHAR(length=50),
        server_default=sa.text("'user'::character varying"),
        existing_nullable=False,
    )
