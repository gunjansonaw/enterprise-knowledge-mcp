"""make index (T302): every chunk gets an embedding, in batches, with the chosen embedder."""

import math

import pytest
from sqlalchemy import func, select

from clearance.knowledge.models import Chunk
from clearance.search.embeddings import FakeEmbedder
from clearance.search.indexing import build_index, embed_chunks

pytestmark = pytest.mark.db

SEED_42_CHUNKS = 671


class CountingEmbedder(FakeEmbedder):
    def __init__(self) -> None:
        self.batches: list[int] = []

    def embed_documents(self, texts):
        self.batches.append(len(texts))
        return super().embed_documents(texts)


def test_index_fills_every_embedding_in_batches(seeded_db):
    embedder = CountingEmbedder()
    embedder.batch_size = 200
    result = build_index(seeded_db, embedder)

    assert (result.chunks, result.embedded) == (SEED_42_CHUNKS, SEED_42_CHUNKS)
    assert result.postings > 0
    assert seeded_db.scalar(select(func.count()).where(Chunk.token_count.is_(None))) == 0
    assert embedder.batches == [200, 200, 200, 71]
    empty = seeded_db.scalar(select(func.count()).where(Chunk.embedding.is_(None)))
    assert empty == 0


def test_stored_vectors_match_the_embedder(seeded_db):
    build_index(seeded_db, FakeEmbedder())
    chunk = seeded_db.get(Chunk, "doc-0007#0")
    expected = FakeEmbedder().embed_documents([chunk.text])[0]
    assert all(math.isclose(a, b, abs_tol=1e-6) for a, b in zip(chunk.embedding, expected))


def test_embedding_again_skips_chunks_that_have_one(seeded_db):
    build_index(seeded_db, FakeEmbedder())
    assert embed_chunks(seeded_db, FakeEmbedder()) == 0
