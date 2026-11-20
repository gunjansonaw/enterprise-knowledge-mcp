"""The access rule every read goes through. TODO (Days 1-2).

`can_read` must be a SQL expression, so it can sit inside the BM25 candidate query, the
pgvector query and every MCP tool. Filtering after retrieval or ranking is not allowed:
see docs/adr/0002-authorization-inside-retrieval.md.
"""

from dataclasses import dataclass

from sqlalchemy import ColumnElement


@dataclass(frozen=True)
class Caller:
    """Who is asking, taken from a verified token."""

    user_id: str
    roles: frozenset[str]
    groups: frozenset[str]


def can_read(caller: Caller) -> ColumnElement[bool]:
    """Return a WHERE clause that keeps only the records this caller may read."""
    raise NotImplementedError("Days 1-2: access rule not implemented yet")
