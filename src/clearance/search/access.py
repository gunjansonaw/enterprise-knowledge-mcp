"""The access rule every read goes through.

`can_read` is a SQL expression, so it sits inside the BM25 candidate query, the pgvector
query and every MCP tool. Filtering after retrieval or ranking is not allowed: see
docs/adr/0002-authorization-inside-retrieval.md.

The rule, from docs/permission-model.md. A caller can read a record when any one holds:

1. The record is public.
2. The caller is not a VIEWER, the record is team-only, and the caller is a member or the
   manager of the owning team.
3. The caller is not a VIEWER, the record is restricted, and a grant names the caller or the
   caller's team.

Nothing else grants access, and no role bypasses it: ADMIN reads what an ENGINEER reads.
"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import ColumnElement, and_, exists, false, or_, select

from clearance.knowledge.models import (
    AccessGrant,
    PrincipalType,
    RecordType,
    Role,
    Team,
    Visibility,
)


@dataclass(frozen=True)
class Caller:
    """Who is asking, taken from a verified token."""

    user_id: str
    roles: frozenset[str]
    groups: frozenset[str]


def can_read(caller: Caller, model: type[Any]) -> ColumnElement[bool]:
    """Return a WHERE clause that keeps only the rows of `model` this caller may read.

    `model` is any retrievable model: it has `id`, `visibility`, `owner_team_id` and a
    `RECORD_TYPE` class attribute matching `access_grants.record_type`. Chunks are checked
    against their parent record's grants, since a chunk is a slice of that record.
    """
    public = model.visibility == Visibility.PUBLIC
    if Role.VIEWER.value in caller.roles:
        return public

    teams = sorted(caller.groups)
    manages_owner = exists(
        select(Team.id).where(Team.id == model.owner_team_id, Team.manager_id == caller.user_id)
    )
    team_only = and_(
        model.visibility == Visibility.TEAM,
        or_(model.owner_team_id.in_(teams) if teams else false(), manages_owner),
    )

    if model.RECORD_TYPE == RecordType.CHUNK:
        same_record = and_(
            AccessGrant.record_type == model.record_type,
            AccessGrant.record_id == model.record_id,
        )
    else:
        same_record = and_(
            AccessGrant.record_type == RecordType(model.RECORD_TYPE),
            AccessGrant.record_id == model.id,
        )
    named = and_(
        AccessGrant.principal_type == PrincipalType.USER,
        AccessGrant.principal_id == caller.user_id,
    )
    if teams:
        named = or_(
            named,
            and_(
                AccessGrant.principal_type == PrincipalType.TEAM,
                AccessGrant.principal_id.in_(teams),
            ),
        )
    granted = exists(select(AccessGrant.record_id).where(same_record, named))
    restricted = and_(model.visibility == Visibility.RESTRICTED, granted)

    return or_(public, team_only, restricted)
