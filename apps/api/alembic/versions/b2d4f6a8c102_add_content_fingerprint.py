"""add content_fingerprint to media_files with backfill

Revision ID: b2d4f6a8c102
Recreate: 2026-11-09 00:00:00
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "b2d4f6a8c102"
down_revision = "a1c3d5e7f901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_columns = [c["name"] for c in inspector.get_columns("media_files")]
    if "content_fingerprint" not in existing_columns:
        op.add_column("media_files", sa.Column("content_fingerprint", sa.String(128), nullable=True))

    existing_indexes = {ix["name"] for ix in inspector.get_indexes("media_files")}
    if "content_fingerprint" not in existing_columns and "ix_media_files_content_fingerprint" not in existing_indexes:
        op.create_index("ix_media_files_content_fingerprint", "media_files", ["content_fingerprint"])

    # Backfill: compute content fingerprints for rows that lack one, reading real files.
    from app.media.fingerprint import FileFingerprinter

    rows = conn.execute(
        sa.text(
            "SELECT id, file_path FROM media_files "
            "WHERE content_fingerprint IS NULL"
        )
    ).fetchall()
    for file_id, file_path in rows:
        try:
            cf = FileFingerprinter._content_fingerprint_sync(file_path)
            conn.execute(
                sa.text("UPDATE media_files SET content_fingerprint = :fp WHERE id = :i"),
                {"fp": cf, "i": file_id},
            )
        except (OSError, FileNotFoundError, PermissionError):
            # File unreadable/missing: leave NULL; the next scan that touches the
            # file backfills it. Recomputed honestly later.
            continue


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_columns = [c["name"] for c in inspector.get_columns("media_files")]
    if "content_fingerprint" in existing_columns:
        op.drop_index("ix_media_files_content_fingerprint", table_name="media_files")
        op.drop_column("media_files", "content_fingerprint")
