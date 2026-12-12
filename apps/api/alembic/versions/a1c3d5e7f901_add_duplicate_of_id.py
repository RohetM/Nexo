"""add duplicate_of_id to media_files

Revision ID: a1c3d5e7f901
Recreate: 2026-11-09 00:00:00
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "a1c3d5e7f901"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_columns = [c["name"] for c in inspector.get_columns("media_files")]
    if "is_duplicate" not in existing_columns:
        op.add_column(
            "media_files",
            sa.Column("is_duplicate", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
    if "duplicate_of_id" not in existing_columns:
        # NOTE: on SQLite we add the column without a database-level FK constraint
        # (SQLite cannot ALTER-add constraints); integrity is enforced in app code
        # and the declared model relationship.
        op.add_column("media_files", sa.Column("duplicate_of_id", sa.Integer(), nullable=True))
    existing_indexes = {ix["name"] for ix in inspector.get_indexes("media_files")}
    if "is_duplicate" not in existing_columns and "ix_media_files_is_duplicate" not in existing_indexes:
        op.create_index("ix_media_files_is_duplicate", "media_files", ["is_duplicate"])
    if "duplicate_of_id" not in existing_columns and "ix_media_files_duplicate_of_id" not in existing_indexes:
        op.create_index("ix_media_files_duplicate_of_id", "media_files", ["duplicate_of_id"])


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    columns = [c["name"] for c in inspector.get_columns("media_files")]
    if "duplicate_of_id" in columns:
        op.drop_index("ix_media_files_duplicate_of_id", table_name="media_files")
        op.drop_column("media_files", "duplicate_of_id")
