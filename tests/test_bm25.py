"""BM25 (G301). The scoring tests use a three-chunk corpus whose scores were worked out by
hand from the formula in bm25.py, so they check the arithmetic, not just the ranking."""

import math
from collections import Counter

import pytest
from sqlalchemy import func, select

from clearance.knowledge.models import Chunk, ChunkTerm
from clearance.search.bm25 import BM25Params, Posting, index_terms, score, tokenize
from clearance.search.chunking import rebuild_chunks

# --- tokenize ---------------------------------------------------------------------------------


def test_words_are_lowercased_and_stopwords_dropped():
    assert tokenize("The Pool was EXHAUSTED at the edge") == ["pool", "exhausted", "edge"]


@pytest.mark.parametrize(
    ("text", "terms"),
    [
        ("payment-service", ["payment-service", "payment", "service"]),
        ("db.pool.max_size", ["db.pool.max_size", "db", "pool", "max", "size"]),
        ("ENG-18342", ["eng-18342", "eng", "18342"]),
        ("v2.8.1", ["v2.8.1", "v2"]),  # one-character parts are dropped
        ("INC-1042.", ["inc-1042", "inc", "1042"]),  # trailing punctuation isn't joined
    ],
)
def test_identifiers_yield_themselves_and_their_parts(text, terms):
    assert tokenize(text) == terms


def test_punctuation_and_empty_text():
    assert tokenize("") == []
    assert tokenize("... -- !!") == []
    assert tokenize("rollback,then retry;") == ["rollback", "then", "retry"]


def test_overlong_tokens_keep_their_parts_only():
    token = "-".join(["ab"] * 70)  # 209 characters
    assert tokenize(token) == ["ab"] * 70


# --- score: a three-chunk corpus -----------------------------------------------------------------
#
#   d1 "pool pool exhausted"  length 3
#   d2 "pool size"            length 2
#   d3 "deploy rollback"      length 2
#
# n_docs = 3, avg_length = 7/3, k1 = 1.2, b = 0.75
#
# idf(pool), df 2 = ln(1 + (3 - 2 + 0.5) / (2 + 0.5)) = ln(1.6)  = 0.470004
# idf(size), df 1 = ln(1 + (3 - 1 + 0.5) / (1 + 0.5)) = ln(8/3)  = 0.980829
#
# pool in d1: tf 2, norm = 0.25 + 0.75 * 3 / (7/3) = 1.214286
#             0.470004 * 2 * 2.2 / (2 + 1.2 * 1.214286) = 0.470004 * 4.4 / 3.457143 = 0.598186
# pool in d2: tf 1, norm = 0.25 + 0.75 * 2 / (7/3) = 0.892857
#             0.470004 * 2.2 / (1 + 1.2 * 0.892857) = 0.470004 * 2.2 / 2.071429 = 0.499176
# size in d2: 0.980829 * 2.2 / 2.071429 = 1.041708

N_DOCS, AVG_LENGTH = 3, 7 / 3
POOL = [Posting("d1", "pool", 2, 3), Posting("d2", "pool", 1, 2)]
SIZE = [Posting("d2", "size", 1, 2)]


def approx(expected: dict[str, float]):
    return pytest.approx(expected, abs=1e-6)


def test_one_term_hand_computed():
    assert score(POOL, N_DOCS, AVG_LENGTH, BM25Params()) == approx({"d1": 0.598186, "d2": 0.499176})


def test_two_terms_add_up_hand_computed():
    scores = score(POOL + SIZE, N_DOCS, AVG_LENGTH, BM25Params())
    assert scores == approx({"d1": 0.598186, "d2": 0.499176 + 1.041708})


def test_a_rarer_term_is_worth_more():
    scores = score(POOL + SIZE, N_DOCS, AVG_LENGTH, BM25Params())
    assert scores["d2"] > scores["d1"]  # d2 has the rare "size"


def test_chunks_without_a_query_term_get_no_score():
    assert "d3" not in score(POOL + SIZE, N_DOCS, AVG_LENGTH, BM25Params())


def test_no_postings_no_scores():
    assert score([], N_DOCS, AVG_LENGTH, BM25Params()) == {}


def test_k1_zero_ignores_repeats():
    """With k1 = 0, each matching chunk scores exactly the term's idf."""
    scores = score(POOL, N_DOCS, AVG_LENGTH, BM25Params(k1=0))
    assert scores == approx({"d1": math.log(1.6), "d2": math.log(1.6)})


def test_b_zero_ignores_length():
    """With b = 0: pool in d1 = 0.470004 * 2 * 2.2 / (2 + 1.2) = 0.646255; in d2 = 0.470004."""
    scores = score(POOL, N_DOCS, AVG_LENGTH, BM25Params(b=0))
    assert scores == approx({"d1": 0.646255, "d2": 0.470004})


def test_repeats_saturate():
    """Ten repeats of a term are worth far less than ten times one."""
    once = score([Posting("x", "pool", 1, 2)], N_DOCS, AVG_LENGTH, BM25Params())["x"]
    tenfold = score([Posting("x", "pool", 10, 2)], N_DOCS, AVG_LENGTH, BM25Params())["x"]
    assert once < tenfold < 2.2 * once


def test_a_term_in_every_chunk_still_scores_above_zero():
    postings = [Posting(f"d{i}", "the", 1, 2) for i in range(3)]
    assert all(s > 0 for s in score(postings, 3, 2.0, BM25Params()).values())


@pytest.mark.parametrize(("k1", "b"), [(-0.1, 0.75), (1.2, -0.1), (1.2, 1.1)])
def test_params_are_validated(k1, b):
    with pytest.raises(ValueError):
        BM25Params(k1=k1, b=b)


# --- The index, on seed 42 --------------------------------------------------------------------


@pytest.fixture(scope="module")
def indexed_db(seeded_db):
    rebuild_chunks(seeded_db)
    index_terms(seeded_db)
    return seeded_db


@pytest.mark.db
def test_postings_match_each_chunks_tokens(indexed_db):
    for chunk in indexed_db.scalars(select(Chunk).order_by(Chunk.id)):
        expected = Counter(tokenize(chunk.text))
        postings = indexed_db.execute(
            select(ChunkTerm.term, ChunkTerm.tf).where(ChunkTerm.chunk_id == chunk.id)
        ).all()
        assert dict(postings) == dict(expected), chunk.id
        assert chunk.token_count == sum(expected.values()), chunk.id


@pytest.mark.db
def test_reindexing_replaces_postings(indexed_db):
    before = indexed_db.scalar(select(func.count()).select_from(ChunkTerm))
    assert index_terms(indexed_db) == before
    assert indexed_db.scalar(select(func.count()).select_from(ChunkTerm)) == before


@pytest.mark.db
def test_identifiers_are_indexed_whole(indexed_db):
    owners = set(
        indexed_db.scalars(select(ChunkTerm.chunk_id).where(ChunkTerm.term == "eng-18342"))
    )
    assert "ENG-18342#0" in owners
