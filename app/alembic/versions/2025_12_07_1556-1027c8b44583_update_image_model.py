"""update image model

Revision ID: 1027c8b44583
Revises: fe01e8680a1c
Create Date: 2025-12-07 15:56:08.577489

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "1027c8b44583"
down_revision: str | Sequence[str] | None = "fe01e8680a1c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("images", sa.Column("url", sa.Text(), nullable=False))
    op.drop_column("images", "image_url")


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column(
        "images",
        sa.Column("image_url", sa.TEXT(), autoincrement=False, nullable=False),
    )
    op.drop_column("images", "url")
