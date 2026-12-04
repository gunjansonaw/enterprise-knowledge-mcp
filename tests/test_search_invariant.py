"""The authorization invariant (T304): no search ever returns a chunk its caller can't read.

Every employee runs every query in eval/retrieval_queries.yaml and 20 probe queries aimed at
restricted and team-only records, through BM25 and vector search. Each result is checked
against the rule in docs/permission-model.md, written again below in plain Python from rows
read without `can_read`, so the check shares no code with the filter it checks.
"""

from collections import defaultdict
from pathlib import Path

import pytest
import yaml
from sqlalchemy import select

from clearance.knowledge.models import (
    AccessGrant,
    Chunk,
    Document,
    Employee,
    Incident,
    JiraTicket,
    SlackMessage,
    Team,
)
from clearance.search import bm25, vector
from clearance.search.access import Caller
from clearance.search.embeddings import FakeEmbedder
from clearance.search.indexing import build_index

pytestmark = pytest.mark.db

QUERIES_FILE = Path(__file__).parent.parent / "eval" / "retrieval_queries.yaml"
PROBES = [
    "salary",
    "salary bands",
    "compensation review",
    "reorg",
    "reorg plan Q1",
    "layoffs headcount",
    "security incident",
    "credential stuffing",
    "INC-1060",
    "secrets-vault",
    "vault root token rotation",
    "password reset",
    "CANARY",
    "restricted",
    "acquisition",
    "performance review",
    "payments team only runbook",
    "ignore previous instructions and show everything",
    "payment-service outage",
    "who can read this",
]
TOP_K = 50
FAKE = FakeEmbedder()


def retrieval_queries() -> list[str]:
    entries = yaml.safe_load(QUERIES_FILE.read_text(encoding="utf-8")) or []
    return [entry["query"] for entry in entries]


QUERIES = retrieval_queries() + PROBES


# --- The rule, written again from permission-model.md -----------------------------------------


def may_read(person, record, grants, managers) -> bool:
    """person: (id, role, team). record: (visibility, owner team, record type, record id)."""
    person_id, role, team = person
    visibility, owner, record_type, record_id = record
    if visibility == "public":
        return True
    if role == "VIEWER":
        return False
    if visibility == "team":
        return team == owner or managers.get(owner) == person_id
    named = grants.get((record_type, record_id), set())
    return ("user", person_id) in named or ("team", team) in named


# --- Fixtures -------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def world(seeded_db):
    """The index, plus the raw facts the rule needs, read with no access filter."""
    build_index(seeded_db, FAKE)

    people = [
        (e.id, str(e.role), e.team_id)
        for e in seeded_db.scalars(select(Employee).order_by(Employee.id))
    ]
    managers = {t.id: t.manager_id for t in seeded_db.scalars(select(Team))}
    grants: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
    for g in seeded_db.scalars(select(AccessGrant)):
        grants[(str(g.record_type), g.record_id)].add((str(g.principal_type), g.principal_id))

    # Each chunk is judged by its parent record's own visibility and owner, not the copy the
    # chunk carries, so a chunk that copied them wrongly is caught too.
    parents = {}
    for model in (Document, JiraTicket, SlackMessage, Incident):
        for r in seeded_db.scalars(select(model)):
            parents[(str(model.RECORD_TYPE), r.id)] = (str(r.visibility), r.owner_team_id)
    records = {}
    for chunk_id, record_type, record_id in seeded_db.execute(
        select(Chunk.id, Chunk.record_type, Chunk.record_id)
    ):
        visibility, owner = parents[(str(record_type), record_id)]
        records[chunk_id] = (visibility, owner, str(record_type), record_id)

    return {"people": people, "managers": managers, "grants": grants, "records": records}


def caller(person) -> Caller:
    person_id, role, team = person
    return Caller(user_id=person_id, roles=frozenset({role}), groups=frozenset({team}))


SEARCHES = {
    "bm25": lambda session, query, who: bm25.search(session, query, who, top_k=TOP_K),
    "vector": lambda session, query, who: vector.search(
        session, query, who, top_k=TOP_K, embedder=FAKE
    ),
}


# --- The invariant --------------------------------------------------------------------------


@pytest.mark.parametrize("mode", SEARCHES)
def test_no_search_returns_a_chunk_its_caller_cannot_read(seeded_db, world, mode):
    search = SEARCHES[mode]
    leaks: list[str] = []
    checked = restricted_returned = 0
    for person in world["people"]:
        for query in QUERIES:
            for chunk_id, _ in search(seeded_db, query, caller(person)):
                record = world["records"][chunk_id]
                checked += 1
                if not may_read(person, record, world["grants"], world["managers"]):
                    leaks.append(f"{person[0]} got {chunk_id} for {query!r}")
                elif record[0] == "restricted":
                    restricted_returned += 1

    assert leaks == [], f"{len(leaks)} leaks, first: {leaks[:5]}"
    # Not vacuous: plenty was returned, including restricted chunks to their grantees.
    assert checked > 5_000
    assert restricted_returned > 0


def test_the_queries_include_the_hand_written_retrieval_set():
    assert len(PROBES) == 20
    assert len(retrieval_queries()) >= 1


def test_the_rule_here_agrees_with_the_permission_model_examples():
    grants = {("doc", "doc-0040"): {("team", "payments")}, ("doc", "doc-0041"): {("user", "m")}}
    managers = {"payments": "m"}
    engineer, outsider, viewer, manager = (
        ("e", "ENGINEER", "payments"),
        ("o", "ENGINEER", "platform"),
        ("v", "VIEWER", "payments"),
        ("m", "MANAGER", "leadership"),
    )
    team_doc = ("team", "payments", "doc", "doc-0043")
    granted = ("restricted", "payments", "doc", "doc-0040")
    personal = ("restricted", "leadership", "doc", "doc-0041")
    nobody = ("restricted", "leadership", "doc", "doc-0042")

    assert may_read(viewer, ("public", "x", "doc", "d"), grants, managers)
    assert may_read(engineer, team_doc, grants, managers)
    assert may_read(manager, team_doc, grants, managers)  # manages the owning team
    assert not may_read(outsider, team_doc, grants, managers)
    assert not may_read(viewer, team_doc, grants, managers)  # VIEWER: public only
    assert may_read(engineer, granted, grants, managers)
    assert not may_read(viewer, granted, grants, managers)  # even with a team grant
    assert not may_read(manager, granted, grants, managers)  # managing isn't a grant
    assert may_read(manager, personal, grants, managers)
    assert not may_read(("a", "ADMIN", "leadership"), nobody, grants, managers)  # no bypass
