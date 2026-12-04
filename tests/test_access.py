"""`can_read` (G201) beyond the 24-case matrix: it agrees with the plain-Python rule for every
employee and every seeded record, chunks inherit their parent's grants, and no role bypasses
it."""

from datetime import UTC, datetime

import pytest
from access_oracle import can_read as oracle
from sqlalchemy import ColumnElement, select

from clearance.knowledge.models import (
    Chunk,
    Deployment,
    Document,
    Employee,
    Incident,
    JiraTicket,
    RecordType,
    Service,
    SlackMessage,
    Visibility,
)
from clearance.knowledge.seed import build_world
from clearance.search.access import Caller, can_read

pytestmark = pytest.mark.db

MODELS = [Service, Deployment, Incident, JiraTicket, Document, SlackMessage]
WORLD = build_world(42)  # the same data seeded_db loads, for the oracle


def caller_of(employee: Employee) -> Caller:
    return Caller(
        user_id=employee.id,
        roles=frozenset({employee.role.value}),
        groups=frozenset({employee.team_id}),
    )


def readable_ids(session, caller, model) -> set[str]:
    return set(session.scalars(select(model.id).where(can_read(caller, model))))


@pytest.mark.parametrize("model", [*MODELS, Chunk], ids=lambda m: m.__name__)
def test_can_read_is_a_sql_expression_for_every_retrievable_model(model):
    caller = Caller(user_id="x", roles=frozenset({"ENGINEER"}), groups=frozenset({"payments"}))
    assert isinstance(can_read(caller, model), ColumnElement)


@pytest.mark.parametrize("employee_id", [e.id for e in WORLD.employees])
def test_sql_rule_matches_the_oracle_for_every_record(seeded_db, employee_id):
    employee = WORLD.employee(employee_id)
    caller = caller_of(employee)
    for model in MODELS:
        records = [r for r in WORLD.retrievable() if isinstance(r, model)]
        expected = {r.id for r in records if oracle(employee, r, WORLD.grants, WORLD.team_managers)}
        assert readable_ids(seeded_db, caller, model) == expected, model.__name__


def test_viewer_sees_public_records_only(seeded_db):
    contractor = caller_of(WORLD.employee("contractor"))
    for model in MODELS:
        visible = seeded_db.scalars(
            select(model.visibility).where(can_read(contractor, model)).distinct()
        ).all()
        assert set(visible) == {Visibility.PUBLIC}, model.__name__


def test_admin_gets_no_bypass(seeded_db):
    cto = caller_of(WORLD.employee("cto"))
    readable = readable_ids(seeded_db, cto, Document)
    assert {"doc-0040", "doc-0042", "doc-0031"}.isdisjoint(readable)


def test_manager_reads_the_teams_they_manage_but_not_their_restricted_records(seeded_db):
    manager = caller_of(WORLD.employee("eng-manager"))
    readable = readable_ids(seeded_db, manager, Document)
    assert {"doc-0043", "doc-0044", "doc-0007"} <= readable  # payments and platform team docs
    assert "doc-0040" not in readable  # restricted to the payments team, not its manager


def test_a_forged_role_in_the_caller_is_still_bound_by_grants(seeded_db):
    """Even a caller claiming ADMIN reads nothing restricted without a grant."""
    forged = Caller(user_id="contractor", roles=frozenset({"ADMIN"}), groups=frozenset())
    assert "doc-0042" not in readable_ids(seeded_db, forged, Document)


def _chunk(chunk_id: str, doc: Document) -> Chunk:
    return Chunk(
        id=chunk_id,
        record_type=RecordType.DOC,
        record_id=doc.id,
        source_id=f"doc://{doc.id}",
        title=doc.title,
        text="chunk text",
        embedding=None,
        created_at=datetime(2026, 11, 15, tzinfo=UTC),
        owner_team_id=doc.owner_team_id,
        visibility=doc.visibility,
    )


def test_chunks_inherit_their_parents_grants(seeded_db):
    docs = {d.id: d for d in WORLD.documents}
    with seeded_db.begin_nested() as nested:
        seeded_db.add_all(
            [
                _chunk("doc-0040#0", docs["doc-0040"]),  # restricted, granted to payments
                _chunk("doc-0041#0", docs["doc-0041"]),  # restricted, granted to eng-manager
                _chunk("doc-0043#0", docs["doc-0043"]),  # payments team-only
                _chunk("doc-0045#0", docs["doc-0045"]),  # public
            ]
        )
        seeded_db.flush()
        seen = {
            persona: readable_ids(seeded_db, caller_of(WORLD.employee(persona)), Chunk)
            for persona in ["payments-engineer", "platform-engineer", "eng-manager", "contractor"]
        }
        nested.rollback()

    assert seen["payments-engineer"] == {"doc-0040#0", "doc-0043#0", "doc-0045#0"}
    assert seen["platform-engineer"] == {"doc-0045#0"}
    assert seen["eng-manager"] == {"doc-0041#0", "doc-0043#0", "doc-0045#0"}
    assert seen["contractor"] == {"doc-0045#0"}


def test_a_caller_with_no_team_reads_only_public_and_personal_grants(seeded_db):
    loner = Caller(user_id="eng-manager", roles=frozenset({"MANAGER"}), groups=frozenset())
    readable = readable_ids(seeded_db, loner, Document)
    assert "doc-0041" in readable  # granted to eng-manager by name
    assert "doc-0040" not in readable  # granted to a team
