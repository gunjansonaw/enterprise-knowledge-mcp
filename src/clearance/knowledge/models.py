"""Data model: the NovaTech tables described in docs/data-model.md.

Every retrievable model carries `visibility` and `owner_team_id`, plus a `RECORD_TYPE`
class attribute that matches `access_grants.record_type`, so `can_read` can sit inside the
SQL of every query. Primary keys are readable text (`payments-engineer`, `INC-1042`).
"""

import enum
import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from clearance.config import EMBEDDING_DIM
from clearance.db import Base

__all__ = [
    "AccessGrant",
    "AuditEvent",
    "Base",
    "Chunk",
    "ChunkTerm",
    "Decision",
    "Deployment",
    "Document",
    "Employee",
    "Incident",
    "JiraTicket",
    "PrincipalType",
    "RecordType",
    "Role",
    "Service",
    "ServiceDependency",
    "SlackMessage",
    "Team",
    "Visibility",
]


class Role(enum.StrEnum):
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    ENGINEER = "ENGINEER"
    VIEWER = "VIEWER"


class Visibility(enum.StrEnum):
    PUBLIC = "public"
    TEAM = "team"
    RESTRICTED = "restricted"


class RecordType(enum.StrEnum):
    DOC = "doc"
    JIRA = "jira"
    SLACK = "slack"
    INCIDENT = "incident"
    DEPLOY = "deploy"
    SERVICE = "service"
    CHUNK = "chunk"


class PrincipalType(enum.StrEnum):
    USER = "user"
    TEAM = "team"


class Decision(enum.StrEnum):
    ALLOWED = "allowed"
    DENIED = "denied"


def _enum(cls: type[enum.StrEnum], name: str) -> Enum:
    """Store an enum as VARCHAR plus a CHECK constraint, not a native Postgres type."""
    return Enum(
        cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=max(len(m.value) for m in cls),
        values_callable=lambda members: [m.value for m in members],
    )


def _tz() -> DateTime:
    return DateTime(timezone=True)


# --- People and teams (not retrievable) -------------------------------------------------


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    department: Mapped[str] = mapped_column(String(200))
    # teams <-> employees is a cycle; this side is added after both tables exist.
    manager_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.id", use_alter=True, name="fk_teams_manager_id_employees")
    )


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"))
    role: Mapped[Role] = mapped_column(_enum(Role, "role"))
    location: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(32), default="active")


# --- Retrievable records ----------------------------------------------------------------


class Retrievable:
    """Columns and index every record that `can_read` filters must have."""

    RECORD_TYPE: str
    __extra_table_args__: tuple = ()

    visibility: Mapped[Visibility] = mapped_column(_enum(Visibility, "visibility"))

    @declared_attr
    def owner_team_id(cls) -> Mapped[str]:
        return mapped_column(ForeignKey("teams.id"))

    @declared_attr.directive
    def __table_args__(cls) -> tuple:
        return (
            Index(f"ix_{cls.__tablename__}_visibility_owner_team", "visibility", "owner_team_id"),
            *cls.__extra_table_args__,
        )


class Service(Retrievable, Base):
    __tablename__ = "services"
    RECORD_TYPE = RecordType.SERVICE.value

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    criticality: Mapped[str] = mapped_column(String(32))
    environment: Mapped[str] = mapped_column(String(32))
    repository: Mapped[str] = mapped_column(String(500))


class ServiceDependency(Base):
    __tablename__ = "service_dependencies"
    __table_args__ = (CheckConstraint("service_id <> depends_on_id", name="not_self"),)

    service_id: Mapped[str] = mapped_column(ForeignKey("services.id"), primary_key=True)
    depends_on_id: Mapped[str] = mapped_column(ForeignKey("services.id"), primary_key=True)


class Document(Retrievable, Base):
    __tablename__ = "documents"
    RECORD_TYPE = RecordType.DOC.value

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(500))
    type: Mapped[str] = mapped_column(String(64))
    body: Mapped[str] = mapped_column(Text)
    author_id: Mapped[str] = mapped_column(ForeignKey("employees.id"))
    service_id: Mapped[str | None] = mapped_column(ForeignKey("services.id"))
    created_at: Mapped[datetime] = mapped_column(_tz())
    updated_at: Mapped[datetime] = mapped_column(_tz())


class JiraTicket(Retrievable, Base):
    __tablename__ = "jira_tickets"
    RECORD_TYPE = RecordType.JIRA.value

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32))
    priority: Mapped[str] = mapped_column(String(32))
    assignee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"))
    service_id: Mapped[str | None] = mapped_column(ForeignKey("services.id"))
    created_at: Mapped[datetime] = mapped_column(_tz())


class SlackMessage(Retrievable, Base):
    __tablename__ = "slack_messages"
    RECORD_TYPE = RecordType.SLACK.value

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    channel: Mapped[str] = mapped_column(String(100))
    author_id: Mapped[str] = mapped_column(ForeignKey("employees.id"))
    text: Mapped[str] = mapped_column(Text)
    service_id: Mapped[str | None] = mapped_column(ForeignKey("services.id"))
    created_at: Mapped[datetime] = mapped_column(_tz())


class Deployment(Retrievable, Base):
    __tablename__ = "deployments"
    RECORD_TYPE = RecordType.DEPLOY.value

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    service_id: Mapped[str] = mapped_column(ForeignKey("services.id"))
    version: Mapped[str] = mapped_column(String(64))
    environment: Mapped[str] = mapped_column(String(32))
    deployed_by_id: Mapped[str] = mapped_column(ForeignKey("employees.id"))
    status: Mapped[str] = mapped_column(String(32))
    deployed_at: Mapped[datetime] = mapped_column(_tz())


class Incident(Retrievable, Base):
    __tablename__ = "incidents"
    RECORD_TYPE = RecordType.INCIDENT.value

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(500))
    severity: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(32))
    service_id: Mapped[str] = mapped_column(ForeignKey("services.id"))
    root_cause: Mapped[str | None] = mapped_column(Text)
    # Ordered events, each {"at": ISO-8601 time, "event": what happened}.
    timeline: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    caused_by_deployment_id: Mapped[str | None] = mapped_column(ForeignKey("deployments.id"))
    started_at: Mapped[datetime] = mapped_column(_tz())
    resolved_at: Mapped[datetime | None] = mapped_column(_tz())


class Chunk(Retrievable, Base):
    """A searchable slice of a parent record; copies the parent's visibility and owner team."""

    __tablename__ = "chunks"
    RECORD_TYPE = RecordType.CHUNK.value
    __extra_table_args__ = (Index("ix_chunks_record", "record_type", "record_id"),)

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    record_type: Mapped[RecordType] = mapped_column(_enum(RecordType, "record_type"))
    record_id: Mapped[str] = mapped_column(String(64))
    # The parent's source ID (`doc://doc-0007`), title and service, copied so search results
    # and filters never need to join back to the parent table.
    source_id: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(500))
    service_id: Mapped[str | None] = mapped_column(ForeignKey("services.id"))
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    # How many BM25 terms the chunk's text yields: its length in the BM25 formula.
    token_count: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(_tz())


class ChunkTerm(Base):
    """A BM25 posting: how often a term occurs in one chunk.

    Not a record: it is only ever read joined to chunks that pass `can_read`. The primary
    key leads with the term, so looking up a query term is an index scan."""

    __tablename__ = "chunk_terms"

    term: Mapped[str] = mapped_column(String(128), primary_key=True)
    chunk_id: Mapped[str] = mapped_column(
        ForeignKey("chunks.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    tf: Mapped[int] = mapped_column(Integer, CheckConstraint("tf > 0", name="tf_positive"))


# --- Access and audit -------------------------------------------------------------------


class AccessGrant(Base):
    """Who may read a restricted record. The primary key leads with (record_type, record_id)."""

    __tablename__ = "access_grants"

    record_type: Mapped[RecordType] = mapped_column(
        _enum(RecordType, "record_type"), primary_key=True
    )
    record_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    principal_type: Mapped[PrincipalType] = mapped_column(
        _enum(PrincipalType, "principal_type"), primary_key=True
    )
    principal_id: Mapped[str] = mapped_column(String(64), primary_key=True)


class AuditEvent(Base):
    """One row per tool call. `user_id` has no foreign key so audit rows never block deletes."""

    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid.uuid4().hex)
    at: Mapped[datetime] = mapped_column(_tz(), server_default=func.now())
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    tool: Mapped[str] = mapped_column(String(64))
    args_hash: Mapped[str] = mapped_column(String(64))
    decision: Mapped[Decision] = mapped_column(_enum(Decision, "decision"))
    returned_ids: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    latency_ms: Mapped[int] = mapped_column(Integer)
