"""Build the search index: chunk every searchable record, then embed every chunk."""

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from clearance.knowledge.models import Chunk
from clearance.search.bm25 import index_terms
from clearance.search.chunking import rebuild_chunks
from clearance.search.embeddings import Embedder


@dataclass(frozen=True)
class IndexResult:
    chunks: int
    postings: int
    embedded: int


def embed_chunks(
    session: Session,
    embedder: Embedder,
    *,
    batch_size: int | None = None,
    progress: Callable[[int], None] | None = None,
) -> int:
    """Fill every empty chunk embedding, in ID order, one batch at a time.

    Returns how many chunks were embedded. Chunks that already have an embedding are left
    alone. The caller commits.
    """
    size = batch_size or embedder.batch_size
    embedded = 0
    while True:
        batch = session.scalars(
            select(Chunk).where(Chunk.embedding.is_(None)).order_by(Chunk.id).limit(size)
        ).all()
        if not batch:
            return embedded
        vectors = embedder.embed_documents([chunk.text for chunk in batch])
        for chunk, vector in zip(batch, vectors, strict=True):
            chunk.embedding = vector
        session.flush()
        embedded += len(batch)
        if progress:
            progress(embedded)


def build_index(
    session: Session, embedder: Embedder, progress: Callable[[int], None] | None = None
) -> IndexResult:
    """Rebuild every chunk, its BM25 postings and its embedding. The caller commits."""
    chunks = rebuild_chunks(session)
    postings = index_terms(session)
    return IndexResult(chunks, postings, embed_chunks(session, embedder, progress=progress))
