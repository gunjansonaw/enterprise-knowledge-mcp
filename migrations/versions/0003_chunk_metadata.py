"""Chunk metadata: each chunk carries its parent's source ID, title and service.

Chunks are derived data that `make index` rebuilds, so the upgrade clears them before adding
the NOT NULL columns.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DELETE FROM chunks")
    op.add_column("chunks", sa.Column("source_id", sa.String(length=200), nullable=False))
    op.add_column("chunks", sa.Column("title", sa.String(length=500), nullable=False))
    op.add_column("chunks", sa.Column("service_id", sa.String(length=64), nullable=True))
    op.create_foreign_key(
        "fk_chunks_service_id_services", "chunks", "services", ["service_id"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint("fk_chunks_service_id_services", "chunks", type_="foreignkey")
    op.drop_column("chunks", "service_id")
    op.drop_column("chunks", "title")
    op.drop_column("chunks", "source_id")
