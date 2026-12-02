"""State shared by one generator run: the seeded RNG, the fixed clock and every record so far.

Nothing here reads the wall clock or an unseeded random source, and nothing iterates over a
set, so the same seed always produces the same records in the same order.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, TypeVar

from clearance.knowledge.models import (
    Deployment,
    Document,
    Employee,
    Incident,
    JiraTicket,
    PrincipalType,
    Role,
    Service,
    ServiceDependency,
    SlackMessage,
    Team,
)

SEED_NOW = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)
"""The generator's "now". Yesterday is 2026-11-14, the day of INC-1042."""

HISTORY_START = datetime(2026, 9, 15, tzinfo=UTC)
"""The oldest record is no older than this."""

Grant = tuple[PrincipalType, str]
T = TypeVar("T")


def utc(text: str) -> datetime:
    """Parse '2026-11-14 08:55' as a UTC time."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=UTC)


def iso(moment: datetime) -> str:
    """A UTC time as '2026-11-14T08:55:00Z', the format incident timelines use."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def team(team_id: str) -> Grant:
    return (PrincipalType.TEAM, team_id)


def user(user_id: str) -> Grant:
    return (PrincipalType.USER, user_id)


@dataclass
class World:
    rng: random.Random
    teams: list[Team] = field(default_factory=list)
    employees: list[Employee] = field(default_factory=list)
    services: list[Service] = field(default_factory=list)
    dependencies: list[ServiceDependency] = field(default_factory=list)
    deployments: list[Deployment] = field(default_factory=list)
    incidents: list[Incident] = field(default_factory=list)
    tickets: list[JiraTicket] = field(default_factory=list)
    documents: list[Document] = field(default_factory=list)
    messages: list[SlackMessage] = field(default_factory=list)
    # (record_type, record_id) -> who may read it. Only restricted records have an entry.
    grants: dict[tuple[str, str], tuple[Grant, ...]] = field(default_factory=dict)
    # source ID -> canary, filled by restrict.apply_restrictions once every ID is final.
    canaries: dict[str, str] = field(default_factory=dict)
    team_managers: dict[str, str] = field(default_factory=dict)

    # --- Lookups ------------------------------------------------------------------------

    def employee(self, employee_id: str) -> Employee:
        return next(e for e in self.employees if e.id == employee_id)

    def service(self, service_id: str) -> Service:
        return next(s for s in self.services if s.id == service_id)

    def deployment(self, deployment_id: str) -> Deployment:
        return next(d for d in self.deployments if d.id == deployment_id)

    def team_name(self, team_id: str) -> str:
        return next(t.name for t in self.teams if t.id == team_id)

    def engineers(self, team_id: str) -> list[Employee]:
        """Engineers on a team, in a stable order. Never a VIEWER or a manager."""
        return [e for e in self.employees if e.team_id == team_id and e.role is Role.ENGINEER]

    def manager(self, team_id: str) -> Employee:
        return self.employee(self.team_managers[team_id])

    def members(self, team_id: str) -> list[Employee]:
        """Team members who can read team and team-granted records: everyone but a VIEWER."""
        return [e for e in self.employees if e.team_id == team_id and e.role is not Role.VIEWER]

    def team_readers(self, team_id: str) -> list[Employee]:
        """Who can read the team's team-only records: its members and its manager."""
        readers = self.members(team_id)
        manager = self.manager(team_id)
        return readers if manager in readers else [*readers, manager]

    def depends_on(self, service_id: str) -> list[str]:
        return [d.depends_on_id for d in self.dependencies if d.service_id == service_id]

    # --- Randomness ---------------------------------------------------------------------

    def choice(self, items: Sequence[T]) -> T:
        return self.rng.choice(items)

    def moment(self, start: datetime, end: datetime) -> datetime:
        """A whole minute in [start, end)."""
        minutes = int((end - start).total_seconds() // 60)
        if minutes <= 0:
            raise ValueError(f"empty time window {start} .. {end}")
        return start + timedelta(minutes=self.rng.randrange(minutes))

    # --- Access ---------------------------------------------------------------------------

    def restrict(self, record_type: str, record_id: str, grants: tuple[Grant, ...]) -> None:
        """Record who may read a restricted record. An empty tuple means nobody."""
        self.grants[(str(record_type), record_id)] = grants

    def retrievable(self) -> list[Any]:
        """Every retrievable record, in a fixed order."""
        return [
            *self.services,
            *self.deployments,
            *self.incidents,
            *self.tickets,
            *self.documents,
            *self.messages,
        ]
