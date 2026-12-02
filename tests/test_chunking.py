"""Chunking (T301): the splitter on hand-made text, then every seeded record."""

import pytest
from sqlalchemy import func, select

from clearance.knowledge.models import Chunk, Visibility
from clearance.knowledge.seed import build_world
from clearance.knowledge.source_ids import source_id
from clearance.search.chunking import (
    CHUNKED_MODELS,
    chunk_record,
    rebuild_chunks,
    split_text,
)

WORLD = build_world(42)
RECORDS = [r for r in WORLD.retrievable() if isinstance(r, CHUNKED_MODELS)]


def words(n: int, prefix: str = "w") -> str:
    return " ".join(f"{prefix}{i}" for i in range(n))


# --- split_text -----------------------------------------------------------------------------


def test_short_text_is_one_piece_with_paragraphs_kept():
    assert split_text("Pool exhausted.\n\n  Rolled back   v2.8.1.  ") == [
        "Pool exhausted.\n\nRolled back v2.8.1."
    ]


def test_empty_text_has_no_pieces():
    assert split_text("") == []
    assert split_text(" \n\n \n") == []


def test_long_paragraph_is_cut_at_the_target_with_overlap():
    pieces = split_text(words(600), target=250, overlap=40)
    assert [len(p.split()) for p in pieces] == [250, 250, 180]
    assert pieces[1].split()[:40] == pieces[0].split()[-40:]
    assert pieces[2].split()[-1] == "w599"


def test_cuts_prefer_a_paragraph_break_in_the_back_half():
    text = words(200, "a") + "\n\n" + words(200, "b")
    first, second = split_text(text, target=250, overlap=40)
    assert first == words(200, "a")  # ends at the break, not at word 250
    assert second.startswith(" ".join(words(200, "a").split()[-40:]) + "\n\nb0")
    assert second.endswith("b199")


def test_a_break_in_the_front_half_is_ignored():
    text = words(50, "a") + "\n\n" + words(400, "b")
    first = split_text(text, target=250, overlap=40)[0]
    assert len(first.split()) == 250


def test_every_word_is_in_some_piece_and_order_is_kept():
    text = "\n\n".join(words(n, f"p{n}x") for n in [30, 120, 90, 300, 10, 75])
    pieces = split_text(text, target=100, overlap=20)
    covered: list[str] = []
    for i, piece in enumerate(pieces):
        tokens = piece.split()
        assert len(tokens) <= 100
        covered.extend(tokens if i == 0 else tokens[20:])
    assert covered == text.split()


@pytest.mark.parametrize("overlap", [-1, 125, 200])
def test_overlap_must_be_less_than_half_the_target(overlap):
    with pytest.raises(ValueError):
        split_text(words(10), target=250, overlap=overlap)


# --- Seeded records --------------------------------------------------------------------------

SEED_42_CHUNKS = 671
"""Chunks seed 42 produces. A change here means the generator or the chunker changed."""


def test_seed_42_always_produces_the_same_chunks():
    first = [c.id for r in RECORDS for c in chunk_record(r)]
    second = [
        c.id
        for r in build_world(42).retrievable()
        if isinstance(r, CHUNKED_MODELS)
        for c in chunk_record(r)
    ]
    assert first == second
    assert len(first) == SEED_42_CHUNKS


def test_every_chunk_copies_its_records_access_and_identity():
    for record in RECORDS:
        chunks = chunk_record(record)
        assert chunks, record.id
        for n, chunk in enumerate(chunks):
            assert chunk.id == f"{record.id}#{n}"
            assert chunk.visibility in Visibility
            assert chunk.visibility == record.visibility
            assert chunk.owner_team_id == record.owner_team_id
            assert chunk.source_id == source_id(record)
            assert (chunk.record_type, chunk.record_id) == (record.RECORD_TYPE, record.id)
            assert chunk.service_id == record.service_id
            assert chunk.title and chunk.text
            assert len(chunk.text.split()) <= 250


def test_tickets_and_incidents_lead_with_their_key():
    by_id = {r.id: r for r in RECORDS}
    assert chunk_record(by_id["ENG-18342"])[0].text.startswith("ENG-18342: ")
    assert chunk_record(by_id["INC-1042"])[0].text.startswith("INC-1042: ")
    assert chunk_record(by_id["doc-0007"])[0].title == by_id["doc-0007"].title


def test_long_documents_split_into_several_chunks():
    split = [r.id for r in RECORDS if len(chunk_record(r)) > 1]
    assert split, "seed 42 should have at least one document longer than 250 words"


@pytest.mark.db
def test_rebuild_writes_the_same_chunks_to_the_database(seeded_db):
    assert rebuild_chunks(seeded_db) == SEED_42_CHUNKS
    first = seeded_db.scalars(select(Chunk.id).order_by(Chunk.id)).all()
    assert rebuild_chunks(seeded_db) == SEED_42_CHUNKS  # a second run replaces, not appends
    assert seeded_db.scalars(select(Chunk.id).order_by(Chunk.id)).all() == first
    missing = seeded_db.scalar(
        select(func.count()).where(
            (Chunk.source_id == "") | (Chunk.owner_team_id.is_(None)) | Chunk.embedding.is_not(None)
        )
    )
    assert missing == 0
