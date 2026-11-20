# Permission model

Written on Day 1. The rule below becomes `can_read` in `src/clearance/search/access.py`, and every search and every MCP tool applies it inside its SQL.

## Roles

ADMIN, MANAGER, ENGINEER, VIEWER

## Groups

One group per team.

## Visibility levels

| Level | Who can read it |
| --- | --- |
| public | TODO |
| team | TODO |
| restricted | TODO |

## The rule

In words: TODO

As SQL: TODO

## Personas

| Persona | Role | Groups |
| --- | --- | --- |
| payments-engineer | ENGINEER | payments |
| platform-engineer | ENGINEER | platform |
| eng-manager | MANAGER | TODO |
| contractor | VIEWER | TODO |

## Tests

For every role and visibility level, a test proves who can and can't read. List them here: TODO
