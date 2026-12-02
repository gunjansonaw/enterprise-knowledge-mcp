import pytest
from alembic import command
from sqlalchemy import create_engine, inspect

from clearance.db import Base

pytestmark = pytest.mark.db


def _tables(url: str) -> set[str]:
    engine = create_engine(url)
    try:
        return set(inspect(engine).get_table_names()) - {"alembic_version"}
    finally:
        engine.dispose()


def test_upgrade_downgrade_upgrade_on_an_empty_database(empty_database):
    url, cfg = empty_database

    command.upgrade(cfg, "head")
    assert _tables(url) == set(Base.metadata.tables)

    command.downgrade(cfg, "0001")
    assert _tables(url) == set()

    command.upgrade(cfg, "head")
    assert _tables(url) == set(Base.metadata.tables)
