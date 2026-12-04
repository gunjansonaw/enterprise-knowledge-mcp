"""BM25 ranking, written from scratch on Postgres postings.

`make index` tokenizes every chunk into `chunk_terms` (term, chunk, term frequency) and stores
each chunk's length in `chunks.token_count`. A search then:

1. tokenizes the query the same way;
2. in SQL, fetches the postings of the query terms, joined to the chunks that pass
   `can_read`, plus the count and average length of those readable chunks;
3. scores them in Python with the BM25 formula below.

Document frequency, the document count and the average length all come from the chunks the
caller may read. A record the caller can't see therefore changes neither which chunks match
nor any score: its words can't be probed through ranking.

    score(chunk) = sum over query terms t found in the chunk of
        idf(t) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / avg_length))
    idf(t) = ln(1 + (n_docs - df + 0.5) / (df + 0.5))

This idf (Lucene's) is never negative, so a term that occurs in most chunks still counts a
little instead of pushing a chunk down.
"""

import math
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from clearance.knowledge.models import Chunk, ChunkTerm
from clearance.search.access import Caller, can_read

MAX_TOP_K = 100
MAX_TERM_LENGTH = 128  # chunk_terms.term is VARCHAR(128)

STOPWORDS = frozenset(
    "a an and are as at be by for from in is it its of on or that the this to was were with".split()
)
# A token is letters and digits, optionally joined by '.', '_' or '-': payment-service,
# db.pool.max_size, ENG-18342 and v2.8.1 each stay one token.
_TOKEN = re.compile(r"[a-z0-9]+(?:[._-][a-z0-9]+)*")
_PART = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """The BM25 terms of a text, in order, lowercased.

    A joined token yields itself and then each of its parts, so `db.pool.max_size` matches a
    search for the exact setting and a search for "pool size". Stopwords and one-character
    parts are dropped.
    """
    terms: list[str] = []
    for token in _TOKEN.findall(text.lower()):
        parts = _PART.findall(token)
        if len(parts) > 1 and len(token) <= MAX_TERM_LENGTH:
            terms.append(token)
        terms.extend(
            part
            for part in parts
            if len(part) > 1 and part not in STOPWORDS and len(part) <= MAX_TERM_LENGTH
        )
    return terms


@dataclass(frozen=True)
class BM25Params:
    """k1: how quickly repeats of a term stop adding score. b: how much length is penalised."""

    k1: float = 1.2
    b: float = 0.75

    def __post_init__(self) -> None:
        if self.k1 < 0 or not 0 <= self.b <= 1:
            raise ValueError("BM25 needs k1 >= 0 and 0 <= b <= 1")


@dataclass(frozen=True)
class Posting:
    """One query term in one readable chunk."""

    chunk_id: str
    term: str
    tf: int
    length: int  # the chunk's token count


def score(
    postings: Iterable[Posting], n_docs: int, avg_length: float, params: BM25Params
) -> dict[str, float]:
    """BM25 score of every chunk that has at least one query term.

    `postings` must hold every posting of the query terms in the chunks being searched, and
    only those chunks, because document frequency is counted from them. `n_docs` and
    `avg_length` describe the same chunks.
    """
    postings = list(postings)
    document_frequency = Counter(p.term for p in postings)
    scores: dict[str, float] = {}
    for p in postings:
        df = document_frequency[p.term]
        idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
        length_norm = 1 - params.b + params.b * p.length / avg_length
        term_score = idf * p.tf * (params.k1 + 1) / (p.tf + params.k1 * length_norm)
        scores[p.chunk_id] = scores.get(p.chunk_id, 0.0) + term_score
    return scores


def index_terms(session: Session) -> int:
    """Rebuild every BM25 posting and chunk token count from the chunks' text.

    Returns how many postings were written. The caller commits.
    """
    session.execute(delete(ChunkTerm))
    rows: list[dict[str, object]] = []
    for chunk in session.scalars(select(Chunk).order_by(Chunk.id)):
        terms = tokenize(chunk.text)
        chunk.token_count = len(terms)
        rows.extend(
            {"term": term, "chunk_id": chunk.id, "tf": tf}
            for term, tf in sorted(Counter(terms).items())
        )
    session.flush()
    if rows:
        session.execute(insert(ChunkTerm), rows)
    return len(rows)


def search(
    session: Session,
    query: str,
    caller: Caller,
    top_k: int = 10,
    params: BM25Params | None = None,
) -> list[tuple[str, float]]:
    """Return (chunk_id, BM25 score) pairs the caller may read, best first.

    Both queries below read only chunks that pass `can_read`, so the corpus statistics and
    the candidates are the caller's own. Ties break on chunk ID, so results are stable.
    """
    if not 1 <= top_k <= MAX_TOP_K:
        raise ValueError(f"top_k must be between 1 and {MAX_TOP_K}")
    terms = sorted(set(tokenize(query)))
    if not terms:
        return []

    readable = (
        select(Chunk.id, Chunk.token_count)
        .where(Chunk.token_count.is_not(None), can_read(caller, Chunk))
        .subquery("readable")
    )
    n_docs, avg_length = session.execute(
        select(func.count(), func.avg(readable.c.token_count))
    ).one()
    rows = session.execute(
        select(ChunkTerm.chunk_id, ChunkTerm.term, ChunkTerm.tf, readable.c.token_count)
        .join(readable, readable.c.id == ChunkTerm.chunk_id)
        .where(ChunkTerm.term.in_(terms))
        .order_by(ChunkTerm.chunk_id, ChunkTerm.term)
    )
    postings = [Posting(chunk_id, term, tf, length) for chunk_id, term, tf, length in rows]
    if not postings:
        return []

    scores = score(postings, n_docs, float(avg_length), params or BM25Params())
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:top_k]
