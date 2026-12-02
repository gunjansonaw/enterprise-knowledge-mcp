"""Embedders (T302). Only FakeEmbedder runs for real; the Voyage client is tested against a
mock transport, so no test touches the network."""

import json
import math

import httpx
import pytest

from clearance.config import EMBEDDING_DIM
from clearance.search.embeddings import (
    VOYAGE_URL,
    EmbeddingError,
    FakeEmbedder,
    VoyageEmbedder,
)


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


# --- VoyageEmbedder, against a mock transport --------------------------------------------------

KEY = "pa-test-key-not-real"


def voyage(handler, **kwargs) -> VoyageEmbedder:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return VoyageEmbedder(KEY, client=client, sleep=lambda _: None, **kwargs)


def ok(request: httpx.Request) -> httpx.Response:
    """Answer like Voyage: one vector per input, listed in reverse to test the index sort."""
    texts = json.loads(request.content)["input"]
    data = [
        {"object": "embedding", "index": i, "embedding": [float(i)] * EMBEDDING_DIM}
        for i in range(len(texts))
    ]
    return httpx.Response(200, json={"object": "list", "data": data[::-1], "usage": {}})


def test_voyage_request_matches_the_api():
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return ok(request)

    embedder = voyage(handler)
    embedder.embed_documents(["first", "second"])
    embedder.embed_query("why did checkout fail")

    document, query = seen
    assert (document.method, str(document.url)) == ("POST", VOYAGE_URL)
    assert document.headers["authorization"] == f"Bearer {KEY}"
    assert json.loads(document.content) == {
        "input": ["first", "second"],
        "model": "voyage-4-lite",
        "input_type": "document",
        "output_dimension": EMBEDDING_DIM,
        "output_dtype": "float",
    }
    assert json.loads(query.content)["input_type"] == "query"


def test_voyage_batches_and_keeps_order():
    sizes: list[int] = []

    def handler(request):
        sizes.append(len(json.loads(request.content)["input"]))
        return ok(request)

    vectors = voyage(handler).embed_documents([f"t{i}" for i in range(300)])
    assert sizes == [128, 128, 44]
    assert len(vectors) == 300
    assert [v[0] for v in vectors[:3]] == [0.0, 1.0, 2.0]  # sorted by index, not list order


def test_voyage_retries_rate_limits_then_succeeds():
    replies = iter([httpx.Response(429, json={"detail": "slow down"}), None])

    def handler(request):
        return next(replies) or ok(request)

    assert len(voyage(handler).embed_documents(["x"])) == 1


def test_voyage_fails_fast_on_a_client_error_without_leaking_the_key():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(401, json={"detail": "Provided API key is invalid."})

    with pytest.raises(EmbeddingError, match="401") as error:
        voyage(handler).embed_query("x")
    assert calls == 1
    assert KEY not in str(error.value)


def test_voyage_gives_up_after_repeated_server_errors():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(503, text="unavailable")

    with pytest.raises(EmbeddingError, match="3 times"):
        voyage(handler, max_attempts=3).embed_query("x")
    assert calls == 3


def test_voyage_rejects_vectors_of_the_wrong_width():
    def handler(request):
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1] * 256}]})

    with pytest.raises(EmbeddingError, match="wide"):
        voyage(handler).embed_query("x")


def test_voyage_needs_a_key():
    with pytest.raises(ValueError, match="VOYAGE_API_KEY"):
        VoyageEmbedder(None)
