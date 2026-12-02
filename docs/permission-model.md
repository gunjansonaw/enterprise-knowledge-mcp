# Permission model

Every search and every MCP tool applies one rule, `can_read(caller, record)`, inside its SQL. No role bypasses it, ADMIN included.

## Roles

| Role | Can read | Extra powers |
| --- | --- | --- |
| ENGINEER | Public records, their team's team-only records, and restricted records granted to them or their team | None |
| MANAGER | Everything an ENGINEER can, plus team-only records of the teams they manage | None |
| ADMIN | Everything an ENGINEER can | Manages access grants; every change is audited |
| VIEWER | Public records only | None |

## Visibility levels

| Level | Who can read it |
| --- | --- |
| public | Every signed-in user, VIEWER included |
| team | Members of the owning team and that team's manager; never a VIEWER |
| restricted | Only users and teams named in the record's grants; never a VIEWER; no role bypass |

## The rule

A caller can read a record when any one of these holds:

1. The record is public.
2. The caller is not a VIEWER, the record is team-only, and the caller is a member or the manager of the owning team.
3. The caller is not a VIEWER, the record is restricted, and a grant names the caller or the caller's team.

Nothing else grants access. A record the caller can't read is treated exactly like a record that doesn't exist ([ADR-0004](adr/0004-say-nothing-about-hidden-records.md)).

As SQL: `can_read(caller, model)` in `src/clearance/search/access.py`, one WHERE clause that sits inside the BM25 query, the vector query and every tool. Managers are looked up in `teams.manager_id`, and chunks are checked against their parent record's grants.

## Personas

| Persona | Role | Team | Manages |
| --- | --- | --- | --- |
| payments-engineer | ENGINEER | payments | none |
| platform-engineer | ENGINEER | platform | none |
| eng-manager | MANAGER | eng-leadership | payments, platform |
| contractor | VIEWER | payments | none |

The contractor sits on the payments team on purpose. Same team as the payments engineer, but public records only, which makes the demo contrast obvious.

## Test matrix

Each cell is a test in `tests/test_access_matrix.py`. "Yes" means the record comes back; "no" means the caller gets the neutral not-found reply.

| Record | payments-engineer | platform-engineer | eng-manager | contractor |
| --- | --- | --- | --- | --- |
| Public doc | yes | yes | yes | yes |
| Payments team-only runbook | yes | no | yes | no |
| Platform team-only runbook | no | yes | yes | no |
| Restricted, granted to the payments team | yes | no | no | no |
| Restricted, granted to eng-manager only | no | no | yes | no |
| Restricted, no grants | no | no | no | no |
