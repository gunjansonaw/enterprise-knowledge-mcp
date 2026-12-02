"""Shared fixtures. Database tests get a fresh, migrated `clearance_test` database."""

from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from clearance.config import settings

TEST_DB_NAME = "clearance_test"


@contextmanager
def fresh_database(name: str) -> Iterator[str]:
    """Create an empty database called `name`, yield its URL, and drop it afterwards.

    Skips the test when no Postgres server is reachable.
    """
    admin_url = make_url(settings.database_url).set(database="postgres")
    # Without a timeout, a connect to a closed port can hang for minutes on Windows.
    admin = create_engine(
        admin_url, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3}
    )
    try:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    except Exception as exc:  # no server, wrong credentials, etc.
        admin.dispose()
        pytest.skip(f"database not reachable ({type(exc).__name__}); run `make up` first")
    try:
        yield (
            make_url(settings.database_url).set(database=name).render_as_string(hide_password=False)
        )
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


@contextmanager
def pointed_at(url: str) -> Iterator[Config]:
    """Point settings (and so migrations/env.py) at `url`; yield an Alembic config."""
    original = settings.database_url
    settings.database_url = url
    try:
        yield Config("alembic.ini")
    finally:
        settings.database_url = original


@pytest.fixture(scope="session")
def test_database_url() -> Iterator[str]:
    """A clearance_test database migrated to head, shared by the whole session."""
    with fresh_database(TEST_DB_NAME) as url, pointed_at(url) as alembic_cfg:
        command.upgrade(alembic_cfg, "head")
        yield url


@pytest.fixture(scope="session")
def db_engine(test_database_url):
    engine = create_engine(test_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def db(db_engine):
    """A session whose work is rolled back after each test."""
    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def empty_database() -> Iterator[tuple[str, Config]]:
    """A throwaway, unmigrated database and an Alembic config pointed at it."""
    with fresh_database("clearance_scratch_test") as url, pointed_at(url) as alembic_cfg:
        yield url, alembic_cfg


@pytest.fixture(scope="module")
def seeded_db(db_engine):
    """NovaTech (seed 42), loaded once per test module and rolled back afterwards.

    For read-only tests. Don't mix it with the `db` fixture in the same module: the seed's
    TRUNCATE holds table locks until this fixture's transaction ends.
    """
    from clearance.knowledge.seed import seed_database

    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        seed_database(session, 42)
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
