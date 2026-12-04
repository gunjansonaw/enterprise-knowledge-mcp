"""Vector search (T303), on seed 42 indexed with FakeEmbedder."""

import math

import pytest
from access_oracle import can_read as oracle
from sqlalchemy import select

from clearance.config import settings
from clearance.knowledge.models import Chunk, Employee, Visibility
from clearance.knowledge.seed import build_world
from clearance.search import vector
from clearance.search.access import Caller
from clearance.search.chunking import CHUNKED_MODELS
from clearance.search.embeddings import FakeEmbedder
from clearance.search.indexing import build_index

pytestmark = pytest.mark.db

WORLD = build_world(42)
PARENTS = {r.id: r for r in WORLD.retrievable() if isinstance(r, CHUNKED_MODELS)}
PERSONAS = ["payments-engineer", "platform-engineer", "eng-manager", "contractor", "cto"]
QUERIES = [
    "connection pool exhaustion after the payment-service deploy",
    "salary bands",
    "reorg plan",
    "security incident credential stuffing",
    "INC-1060",
    "how do I roll back a deploy",
]
FAKE = FakeEmbedder()


def caller_of(employee: Employee) -> Caller:
    return Caller(employee.id, frozenset({employee.role.value}), frozenset({employee.team_id}))


def persona(username: str) -> Caller:
    return caller_of(WORLD.employee(username))


def parent_of(chunk_id: str):
    return PARENTS[chunk_id.rsplit("#", 1)[0]]


@pytest.fixture(scope="module")
def indexed_db(seeded_db):
    build_index(seeded_db, FAKE)
    return seeded_db


def search(session, query, username, top_k=10):
    return vector.search(session, query, persona(username), top_k=top_k, embedder=FAKE)


@pytest.mark.parametrize("username", PERSONAS)
def test_every_result_is_readable_and_ranked_best_first(indexed_db, username):
    employee = WORLD.employee(username)
    for query in QUERIES:
        results = search(indexed_db, query, username)
        assert 0 < len(results) <= 10
        scores = [score for _, score in results]
        assert scores == sorted(scores, reverse=True)
        for chunk_id, _ in results:
            parent = parent_of(chunk_id)
            assert oracle(employee, parent, WORLD.grants, WORLD.team_managers), (query, chunk_id)


def test_the_viewer_only_gets_public_chunks(indexed_db):
    for query in QUERIES:
        for chunk_id, _ in search(indexed_db, query, "contractor"):
            assert parent_of(chunk_id).visibility is Visibility.PUBLIC


def test_the_flagship_incident_ranks_near_the_top(indexed_db):
    query = "connection pool exhaustion after the payment-service deploy"
    top = {parent_of(c).id for c, _ in search(indexed_db, query, "payments-engineer", top_k=5)}
    assert top & {"doc-0007", "INC-1042", "ENG-18342"}


def test_a_restricted_chunk_is_found_only_by_those_who_may_read_it(indexed_db):
    text = indexed_db.get(Chunk, "doc-0040#0").text  # restricted, granted to payments

    granted = search(indexed_db, text, "payments-engineer", top_k=5)
    assert granted[0][0] == "doc-0040#0"
    assert math.isclose(granted[0][1], 1.0, abs_tol=1e-4)

    denied = search(indexed_db, text, "platform-engineer", top_k=5)
    assert "doc-0040#0" not in {c for c, _ in denied}
    assert len(denied) == 5  # filtered inside the query, so the caller still gets top_k


def test_chunks_without_an_embedding_are_skipped(indexed_db):
    with indexed_db.begin_nested() as nested:
        indexed_db.get(Chunk, "doc-0040#0").embedding = None
        indexed_db.flush()
        text = indexed_db.get(Chunk, "doc-0040#0").text
        found = {c for c, _ in search(indexed_db, text, "payments-engineer")}
        nested.rollback()
    assert "doc-0040#0" not in found


def test_results_are_stable(indexed_db):
    first = search(indexed_db, "deploy rollback runbook", "eng-manager")
    assert search(indexed_db, "deploy rollback runbook", "eng-manager") == first


def test_the_embedder_defaults_to_the_setting(indexed_db, monkeypatch):
    monkeypatch.setattr(settings, "embedder", "fake")
    caller = persona("payments-engineer")
    assert vector.search(indexed_db, "pool", caller) == search(
        indexed_db, "pool", "payments-engineer"
    )


def test_a_blank_query_returns_nothing(indexed_db):
    assert search(indexed_db, "   ", "payments-engineer") == []


@pytest.mark.parametrize("top_k", [0, -1, 101])
def test_top_k_is_bounded(indexed_db, top_k):
    with pytest.raises(ValueError):
        search(indexed_db, "pool", "payments-engineer", top_k=top_k)


def test_ids_returned_exist(indexed_db):
    ids = {c for c, _ in search(indexed_db, "payment-service", "eng-manager")}
    assert set(indexed_db.scalars(select(Chunk.id).where(Chunk.id.in_(ids)))) == ids
