"""The permission rule from docs/permission-model.md, in plain Python, for tests only.

Production code never uses this: every query applies the SQL `can_read`. Tests use it as an
independent oracle to check generated data and, later, the SQL rule itself.
"""

from typing import Any

from clearance.knowledge.models import Employee, PrincipalType, Role, Visibility

Grants = dict[tuple[str, str], tuple[tuple[PrincipalType, str], ...]]


def can_read(
    employee: Employee, record: Any, grants: Grants, team_managers: dict[str, str]
) -> bool:
    if record.visibility is Visibility.PUBLIC:
        return True
    if employee.role is Role.VIEWER:
        return False
    if record.visibility is Visibility.TEAM:
        return (
            employee.team_id == record.owner_team_id
            or team_managers.get(record.owner_team_id) == employee.id
        )
    named = grants.get((str(record.RECORD_TYPE), record.id), ())
    return (PrincipalType.USER, employee.id) in named or (
        PrincipalType.TEAM,
        employee.team_id,
    ) in named
