"""BM25 ranking, implemented from scratch. TODO (Week 5).

Steps: tokenize, normalize, look up term and document frequencies, score with tunable k1
and b, return the top k. Candidates must already pass `can_read`, so scoring never sees a
chunk the caller can't read.
"""

from dataclasses import dataclass

from clearance.search.access import Caller


@dataclass(frozen=True)
class BM25Params:
    k1: float = 1.2
    b: float = 0.75


def search(
    query: str, caller: Caller, top_k: int = 10, params: BM25Params | None = None
) -> list[tuple[str, float]]:
    """Return (chunk_id, score) pairs the caller may read, best first."""
    raise NotImplementedError("Week 5: BM25 not implemented yet")
