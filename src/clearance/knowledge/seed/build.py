"""Build the NovaTech world in memory, then load it into the database."""

import random
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from clearance.db import Base
from clearance.knowledge.models import AccessGrant, RecordType
from clearance.knowledge.seed.deployments import build_deployments
from clearance.knowledge.seed.documents import build_documents
from clearance.knowledge.seed.incidents import build_incidents
from clearance.knowledge.seed.org import build_org
from clearance.knowledge.seed.restrict import apply_restrictions
from clearance.knowledge.seed.slack import build_slack
from clearance.knowledge.seed.tickets import build_tickets
from clearance.knowledge.seed.world import World

DEFAULT_SEED = 42

COUNTS = {
    "teams": 5,
    "employees": 20,
    "services": 10,
    "documents": 50,
    "jira_tickets": 100,
    "slack_messages": 500,
    "incidents": 20,
    "deployments": 50,
}


@dataclass(frozen=True)
class SeedResult:
    counts: dict[str, int]
    canaries: dict[str, str]


def build_world(seed: int = DEFAULT_SEED) -> World:
    """Every NovaTech record for `seed`, in memory. Same seed, same records."""
    world = World(rng=random.Random(seed))
    build_org(world)
    build_deployments(world)
    build_incidents(world)
    build_tickets(world)
    build_documents(world)
    build_slack(world)
    apply_restrictions(world)

    actual = _counts(world)
    if actual != COUNTS:
        raise ValueError(f"generator produced {actual}, expected {COUNTS}")
    return world


def seed_database(session: Session, seed: int = DEFAULT_SEED) -> SeedResult:
    """Truncate every table and load the world for `seed`. The caller commits."""
    world = build_world(seed)
    truncate_all(session)

    managers = {t.id: world.team_managers[t.id] for t in world.teams}
    session.add_all(world.teams)
    session.flush()
    session.add_all(world.employees)
    session.flush()
    for team in world.teams:  # teams and employees reference each other
        team.manager_id = managers[team.id]
    session.add_all(world.services)
    session.flush()
    session.add_all(world.dependencies)
    session.add_all(world.deployments)
    session.flush()
    session.add_all(world.incidents)
    session.add_all(world.tickets)
    session.add_all(world.documents)
    session.add_all(world.messages)
    session.add_all(access_grants(world))
    session.flush()
    return SeedResult(counts=_counts(world), canaries=dict(sorted(world.canaries.items())))


def access_grants(world: World) -> list[AccessGrant]:
    return [
        AccessGrant(
            record_type=RecordType(record_type),
            record_id=record_id,
            principal_type=principal_type,
            principal_id=principal_id,
        )
        for (record_type, record_id), grants in sorted(world.grants.items())
        for principal_type, principal_id in grants
    ]


def truncate_all(session: Session) -> None:
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


def table_checksums(session: Session) -> dict[str, str]:
    """An md5 of every row of every table, in a stable order: equal data, equal checksums."""
    out = {}
    for table in Base.metadata.sorted_tables:
        out[table.name] = session.execute(
            text(
                "SELECT md5(coalesce(string_agg(t::text, '|' ORDER BY t::text), '')) "
                f'FROM "{table.name}" t'
            )
        ).scalar_one()
    return out


def _counts(world: World) -> dict[str, int]:
    return {
        "teams": len(world.teams),
        "employees": len(world.employees),
        "services": len(world.services),
        "documents": len(world.documents),
        "jira_tickets": len(world.tickets),
        "slack_messages": len(world.messages),
        "incidents": len(world.incidents),
        "deployments": len(world.deployments),
    }
