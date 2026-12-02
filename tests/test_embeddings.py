"""Embedders (T302). Only FakeEmbedder runs for real; the Voyage client is tested against a
mock transport, so no test touches the network."""

import math

import pytest

from clearance.config import EMBEDDING_DIM
from clearance.search.embeddings import FakeEmbedder


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


# --- FakeEmbedder -----------------------------------------------------------------------------


def test_fake_vectors_are_unit_length_and_the_right_width():
    for text in ["connection pool exhausted", "", "!!!", "a " * 500]:
        vector = FakeEmbedder().embed_query(text)
        assert len(vector) == EMBEDDING_DIM
        assert math.isclose(math.sqrt(sum(x * x for x in vector)), 1.0, rel_tol=1e-9)


def test_fake_embeddings_are_deterministic_across_instances():
    text = "payment-service v2.8.1 lowered db.pool.max_size"
    assert FakeEmbedder().embed_documents([text]) == FakeEmbedder().embed_documents([text])
    assert FakeEmbedder().embed_query(text) == FakeEmbedder().embed_documents([text])[0]


def test_fake_similarity_follows_shared_words():
    fake = FakeEmbedder()
    query = fake.embed_query("connection pool exhaustion")
    related, unrelated = fake.embed_documents(
        ["The connection pool hit exhaustion at 09:12.", "Quarterly offsite agenda and venue."]
    )
    assert cosine(query, related) > 0.4
    assert cosine(query, related) > cosine(query, unrelated)


def test_fake_ignores_case_and_punctuation():
    fake = FakeEmbedder()
    assert fake.embed_query("Pool, EXHAUSTED!") == fake.embed_query("pool exhausted")


@pytest.mark.parametrize("texts", [[], ["one"], ["one", "two", "three"]])
def test_fake_returns_one_vector_per_text(texts):
    assert len(FakeEmbedder().embed_documents(texts)) == len(texts)
