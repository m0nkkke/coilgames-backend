"""add uploaded_by field to images

Revision ID: add_uploaded_by_to_images
Revises: rebuild_hnsw_index
Create Date: 2026-03-08
"""

import sqlalchemy as sa
from alembic import op

revision = "add_uploaded_by_to_images"
down_revision = "rebuild_hnsw_index"
branch_labels = None
depends_on = None


def upgrade() -> None:

    op.add_column("images", sa.Column("uploaded_by", sa.Integer(), nullable=True))

    op.create_index("ix_images_uploaded_by", "images", ["uploaded_by"])

    op.create_foreign_key("fk_images_uploaded_by_user", "images", "users", ["uploaded_by"], ["id"], ondelete="SET NULL")


def downgrade() -> None:

    op.drop_constraint("fk_images_uploaded_by_user", "images", type_="foreignkey")

    op.drop_index("ix_images_uploaded_by", table_name="images")

    op.drop_column("images", "uploaded_by")
