"""BM25 postings: chunk_terms, and each chunk's token count.

Both are derived from chunk text and rebuilt by `make index`.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("chunks", sa.Column("token_count", sa.Integer(), nullable=True))
    op.create_table(
        "chunk_terms",
        sa.Column("term", sa.String(length=128), nullable=False),
        sa.Column("chunk_id", sa.String(length=128), nullable=False),
        sa.Column("tf", sa.Integer(), nullable=False),
        sa.CheckConstraint("tf > 0", name=op.f("ck_chunk_terms_tf_positive")),
        sa.ForeignKeyConstraint(
            ["chunk_id"],
            ["chunks.id"],
            name=op.f("fk_chunk_terms_chunk_id_chunks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("term", "chunk_id", name=op.f("pk_chunk_terms")),
    )
    op.create_index(op.f("ix_chunk_terms_chunk_id"), "chunk_terms", ["chunk_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_chunk_terms_chunk_id"), table_name="chunk_terms")
    op.drop_table("chunk_terms")
    op.drop_column("chunks", "token_count")
