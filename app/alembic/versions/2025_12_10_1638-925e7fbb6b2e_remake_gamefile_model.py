"""remake gamefile model

Revision ID: 925e7fbb6b2e
Revises: 1027c8b44583
Create Date: 2025-12-10 16:38:31.664774

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "925e7fbb6b2e"
down_revision: str | Sequence[str] | None = "1027c8b44583"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "game_files",
        sa.Column("original_filename", sa.String(length=255), nullable=False),
    )
    op.add_column(
        "game_files",
        sa.Column("s3_path", sa.String(length=500), nullable=False),
    )
    op.add_column(
        "game_files",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.alter_column(
        "game_files",
        "created_at",
        existing_type=postgresql.TIMESTAMP(),
        server_default=sa.text("now()"),
        type_=sa.DateTime(timezone=True),
        existing_nullable=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column(
        "game_files",
        "created_at",
        existing_type=sa.DateTime(timezone=True),
        server_default=None,
        type_=postgresql.TIMESTAMP(),
        existing_nullable=False,
    )
    op.drop_column("game_files", "updated_at")
    op.drop_column("game_files", "s3_path")
    op.drop_column("game_files", "original_filename")
