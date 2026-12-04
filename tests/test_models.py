"""Schema contract: every table round-trips, and retrievable models fit `can_read`."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from clearance.config import EMBEDDING_DIM
from clearance.db import Base
from clearance.knowledge.models import (
    AccessGrant,
    AuditEvent,
    Chunk,
    ChunkTerm,
    Decision,
    Deployment,
    Document,
    Employee,
    Incident,
    JiraTicket,
    PrincipalType,
    RecordType,
    Role,
    Service,
    ServiceDependency,
    SlackMessage,
    Team,
    Visibility,
)

RETRIEVABLE = [Service, Document, JiraTicket, SlackMessage, Incident, Deployment, Chunk]
T0 = datetime(2026, 11, 14, 9, 20, tzinfo=UTC)


# --- No database needed -----------------------------------------------------------------


@pytest.mark.parametrize("model", RETRIEVABLE, ids=lambda m: m.__name__)
def test_retrievable_models_have_what_can_read_needs(model):
    columns = sa_inspect(model).columns
    assert {"id", "visibility", "owner_team_id"} <= set(columns.keys())
    assert model.RECORD_TYPE in {t.value for t in RecordType}
    indexed = {tuple(c.name for c in ix.columns) for ix in model.__table__.indexes}
    assert ("visibility", "owner_team_id") in indexed


def test_record_types_are_unique_across_models():
    types = [m.RECORD_TYPE for m in RETRIEVABLE]
    assert len(types) == len(set(types))


def test_every_table_is_covered_by_the_round_trip_test():
    covered = {m.__tablename__ for m in RETRIEVABLE} | {
        "teams",
        "employees",
        "service_dependencies",
        "access_grants",
        "audit_events",
        "chunk_terms",
    }
    assert covered == set(Base.metadata.tables)


# --- Database ---------------------------------------------------------------------------


def _add_one_of_everything(db):
    team = Team(id="payments", name="Payments", department="Engineering")
    db.add(team)
    db.flush()
    manager = Employee(
        id="eng-manager",
        name="Eng Manager",
        email="eng-manager@novatech.example",
        title="Engineering Manager",
        team_id="payments",
        role=Role.MANAGER,
        location="Remote",
    )
    db.add(manager)
    db.flush()
    team.manager_id = manager.id

    common = {"visibility": Visibility.TEAM, "owner_team_id": "payments"}
    service = {"criticality": "critical", "environment": "production"}
    db.add_all(
        [
            Service(
                id="payment-service",
                name="payment-service",
                description="Takes payments",
                repository="git.novatech.example/payments/payment-service",
                **service,
                **common,
            ),
            Service(
                id="auth-service",
                name="auth-service",
                description="Issues tokens",
                repository="git.novatech.example/platform/auth-service",
                visibility=Visibility.PUBLIC,
                owner_team_id="payments",
                **service,
            ),
        ]
    )
    db.flush()
    db.add_all(
        [
            ServiceDependency(service_id="payment-service", depends_on_id="auth-service"),
            Deployment(
                id="dep-0031",
                service_id="payment-service",
                version="v2.8.1",
                environment="production",
                deployed_by_id="eng-manager",
                status="succeeded",
                deployed_at=T0,
                **common,
            ),
        ]
    )
    db.flush()
    db.add_all(
        [
            Document(
                id="doc-0007",
                title="Postmortem: INC-1042",
                type="postmortem",
                body="Pool size dropped from 50 to 10.",
                author_id="eng-manager",
                service_id="payment-service",
                created_at=T0,
                updated_at=T0,
                **common,
            ),
            JiraTicket(
                id="ENG-18342",
                key="ENG-18342",
                title="Restore pool size",
                description="And add a CI check.",
                status="Done",
                priority="High",
                assignee_id="eng-manager",
                service_id="payment-service",
                created_at=T0,
                **common,
            ),
            SlackMessage(
                id="slack-00042",
                channel="payments-oncall",
                author_id="eng-manager",
                text="connection pool timeout",
                service_id="payment-service",
                created_at=T0,
                **common,
            ),
            Incident(
                id="INC-1042",
                key="INC-1042",
                title="Checkout failures",
                severity="SEV1",
                status="resolved",
                service_id="payment-service",
                root_cause="Pool size lowered in v2.8.1",
                timeline=[{"at": "2026-11-14T09:20:00Z", "event": "Checkout errors spike"}],
                caused_by_deployment_id="dep-0031",
                started_at=T0,
                resolved_at=T0,
                **common,
            ),
            Chunk(
                id="doc-0007#0",
                record_type=RecordType.DOC,
                record_id="doc-0007",
                source_id="doc://doc-0007",
                title="Postmortem: INC-1042",
                service_id="payment-service",
                text="Pool size dropped from 50 to 10.",
                embedding=[0.0] * EMBEDDING_DIM,
                created_at=T0,
                **common,
            ),
            ChunkTerm(term="pool", chunk_id="doc-0007#0", tf=2),
            AccessGrant(
                record_type=RecordType.DOC,
                record_id="doc-0007",
                principal_type=PrincipalType.TEAM,
                principal_id="payments",
            ),
            AuditEvent(
                user_id="eng-manager",
                tool="get_incident",
                args_hash="0" * 64,
                decision=Decision.ALLOWED,
                returned_ids=["incident://INC-1042"],
                latency_ms=12,
            ),
        ]
    )
    db.flush()


@pytest.mark.db
def test_one_row_in_every_table_reads_back(db):
    _add_one_of_everything(db)
    db.expire_all()

    assert db.get(Team, "payments").manager_id == "eng-manager"
    assert db.get(Employee, "eng-manager").role is Role.MANAGER
    assert db.get(Service, "payment-service").visibility is Visibility.TEAM
    assert db.get(ServiceDependency, ("payment-service", "auth-service")) is not None
    assert db.get(Deployment, "dep-0031").version == "v2.8.1"
    assert db.get(Document, "doc-0007").body.startswith("Pool size")
    assert db.get(JiraTicket, "ENG-18342").status == "Done"
    assert db.get(SlackMessage, "slack-00042").channel == "payments-oncall"
    incident = db.get(Incident, "INC-1042")
    assert incident.caused_by_deployment_id == "dep-0031"
    assert incident.timeline[0]["event"] == "Checkout errors spike"

    chunk = db.get(Chunk, "doc-0007#0")
    assert chunk.record_type is RecordType.DOC
    assert len(chunk.embedding) == EMBEDDING_DIM
    assert db.get(ChunkTerm, ("pool", "doc-0007#0")).tf == 2

    grant = db.scalars(select(AccessGrant).where(AccessGrant.record_id == "doc-0007")).one()
    assert grant.principal_type is PrincipalType.TEAM

    event = db.scalars(select(AuditEvent)).one()
    assert event.decision is Decision.ALLOWED
    assert event.returned_ids == ["incident://INC-1042"]
    assert event.at is not None
    assert len(event.id) == 32


@pytest.mark.db
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE services SET visibility = 'secret'",
        "UPDATE employees SET role = 'ROOT'",
        "INSERT INTO service_dependencies VALUES ('auth-service', 'auth-service')",
        "UPDATE chunk_terms SET tf = 0",
    ],
    ids=["unknown-visibility", "unknown-role", "self-dependency", "zero-term-frequency"],
)
def test_the_database_rejects_invalid_values(db, statement):
    _add_one_of_everything(db)
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(text(statement))
