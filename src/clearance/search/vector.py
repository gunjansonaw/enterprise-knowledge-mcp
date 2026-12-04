"""Vector search: exact cosine search over chunk embeddings, filtered by `can_read`.

`can_read` sits in the same SQL as the `ORDER BY embedding <=> :q`, so ranking only ever
sees chunks the caller may read, and the caller gets `top_k` readable results even when
the closest matches are records they can't see. There is no HNSW index: at this size an
exact scan is fast, and it never returns fewer rows than asked for after filtering (ADR-0002).
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from clearance.knowledge.models import Chunk
from clearance.search.access import Caller, can_read
from clearance.search.embeddings import Embedder, get_embedder

MAX_TOP_K = 100


def search(
    session: Session,
    query: str,
    caller: Caller,
    top_k: int = 10,
    embedder: Embedder | None = None,
) -> list[tuple[str, float]]:
    """Return (chunk_id, cosine similarity) pairs the caller may read, best first.

    Chunks without an embedding are skipped. Ties break on chunk ID, so results are stable.
    """
    if not 1 <= top_k <= MAX_TOP_K:
        raise ValueError(f"top_k must be between 1 and {MAX_TOP_K}")
    if not query.strip():
        return []

    vector = (embedder or get_embedder()).embed_query(query)
    distance = Chunk.embedding.cosine_distance(vector)
    rows = session.execute(
        select(Chunk.id, distance)
        .where(Chunk.embedding.is_not(None), can_read(caller, Chunk))
        .order_by(distance, Chunk.id)
        .limit(top_k)
    )
    return [(chunk_id, 1.0 - float(dist)) for chunk_id, dist in rows]
