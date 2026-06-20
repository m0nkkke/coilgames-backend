"""rework models

Revision ID: 369311652438
Revises: 3680afc56164
Create Date: 2025-11-19 17:52:22.921537

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "369311652438"
down_revision: str | Sequence[str] | None = "3680afc56164"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "images",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "entity_type",
            sa.Enum(
                "game",
                "review",
                "user",
                name="image_entity_type",
            ),
            nullable=False,
        ),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("image_url", sa.Text(), nullable=False),
        sa.Column("alt_text", sa.String(length=500), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("mime_type", sa.String(length=100), nullable=True),
        sa.Column("weight", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_images")),
    )
    op.create_index(op.f("ix_images_entity_id"), "images", ["entity_id"], unique=False)
    op.create_index(op.f("ix_images_entity_type"), "images", ["entity_type"], unique=False)
    op.create_index(op.f("ix_images_id"), "images", ["id"], unique=False)
    op.drop_index(op.f("ix_game_images_game_id"), table_name="game_images")
    op.drop_table("game_images")
    op.add_column(
        "game_files",
        sa.Column("filename", sa.String(length=255), nullable=False),
    )
    op.add_column(
        "game_files",
        sa.Column("mime_type", sa.String(length=100), nullable=False),
    )
    op.add_column("game_files", sa.Column("file_size", sa.Integer(), nullable=False))
    op.alter_column(
        "game_files",
        "file_type",
        existing_type=sa.VARCHAR(length=50),
        nullable=False,
    )
    op.drop_column("game_files", "file_url")
    op.add_column(
        "game_videos",
        sa.Column("video_platform", sa.String(length=50), nullable=True),
    )
    op.add_column("game_videos", sa.Column("thumbnail_url", sa.Text(), nullable=True))
    op.add_column("game_videos", sa.Column("duration", sa.Integer(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("game_videos", "duration")
    op.drop_column("game_videos", "thumbnail_url")
    op.drop_column("game_videos", "video_platform")
    op.add_column(
        "game_files",
        sa.Column("file_url", sa.TEXT(), autoincrement=False, nullable=False),
    )
    op.alter_column(
        "game_files",
        "file_type",
        existing_type=sa.VARCHAR(length=50),
        nullable=True,
    )
    op.drop_column("game_files", "file_size")
    op.drop_column("game_files", "mime_type")
    op.drop_column("game_files", "filename")
    op.create_table(
        "game_images",
        sa.Column("image_id", sa.INTEGER(), autoincrement=True, nullable=False),
        sa.Column("game_id", sa.INTEGER(), autoincrement=False, nullable=False),
        sa.Column("image_url", sa.TEXT(), autoincrement=False, nullable=False),
        sa.Column(
            "weight",
            sa.NUMERIC(precision=6, scale=3),
            autoincrement=False,
            nullable=False,
        ),
        sa.Column("is_main_image", sa.BOOLEAN(), autoincrement=False, nullable=False),
        sa.Column(
            "alt_text",
            sa.VARCHAR(length=500),
            autoincrement=False,
            nullable=True,
        ),
        sa.Column(
            "created_at",
            postgresql.TIMESTAMP(),
            autoincrement=False,
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["game_id"],
            ["games.id"],
            name=op.f("fk_game_images_game_id_games"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("image_id", name=op.f("pk_game_images")),
    )
    op.create_index(
        op.f("ix_game_images_game_id"),
        "game_images",
        ["game_id"],
        unique=False,
    )
    op.drop_index(op.f("ix_images_id"), table_name="images")
    op.drop_index(op.f("ix_images_entity_type"), table_name="images")
    op.drop_index(op.f("ix_images_entity_id"), table_name="images")
    op.drop_table("images")
