import pytest
from sqlalchemy import text

pytestmark = pytest.mark.db


def test_pgvector_extension_is_installed(db):
    found = db.execute(text("SELECT extname FROM pg_extension WHERE extname = 'vector'")).scalar()
    assert found == "vector"
