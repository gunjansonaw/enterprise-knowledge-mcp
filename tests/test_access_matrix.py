"""The permission matrix from docs/permission-model.md (T205): 6 records x 4 personas.

Each case selects its record with `can_read(caller, Document)` inside the WHERE clause, the
same way every search and tool will. "Yes" means the record comes back; "no" means it
doesn't, exactly as if it didn't exist. The six records are BACKLOG.md Appendix B, story 5.
"""

import pytest
from sqlalchemy import select

from clearance.identity import issue_token
from clearance.identity.deps import caller_from_token
from clearance.knowledge.models import Document, Employee
from clearance.search.access import can_read

PERSONAS = ["payments-engineer", "platform-engineer", "eng-manager", "contractor"]

# record: (description, [payments-engineer, platform-engineer, eng-manager, contractor])
MATRIX = {
    "doc-0045": ("public doc", [True, True, True, True]),
    "doc-0043": ("payments team-only runbook", [True, False, True, False]),
    "doc-0044": ("platform team-only runbook", [False, True, True, False]),
    "doc-0040": ("restricted, granted to the payments team", [True, False, False, False]),
    "doc-0041": ("restricted, granted to eng-manager only", [False, False, True, False]),
    "doc-0042": ("restricted, no grants", [False, False, False, False]),
}

CASES = [
    pytest.param(doc_id, persona, expected, id=f"{doc_id}-{persona}")
    for doc_id, (_, row) in MATRIX.items()
    for persona, expected in zip(PERSONAS, row, strict=True)
]


def caller_for(session, username):
    """The caller a persona's login would produce, through the real token path."""
    employee = session.get(Employee, username)
    return caller_from_token(issue_token(employee.id, employee.role, employee.team_id))


def test_the_matrix_has_24_cases():
    assert len(CASES) == 24


@pytest.mark.db
@pytest.mark.xfail(raises=NotImplementedError, strict=True, reason="can_read lands in G201")
@pytest.mark.parametrize(("doc_id", "persona", "expected"), CASES)
def test_access_matrix(seeded_db, doc_id, persona, expected):
    caller = caller_for(seeded_db, persona)
    found = seeded_db.scalar(
        select(Document.id).where(Document.id == doc_id, can_read(caller, Document))
    )
    assert (found == doc_id) is expected
