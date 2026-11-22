"""Shared fixtures. Database tests get a fresh, migrated `clearance_test` database."""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from clearance.config import settings

TEST_DB_NAME = "clearance_test"


def _admin_engine():
    url = make_url(settings.database_url).set(database="postgres")
    return create_engine(url, isolation_level="AUTOCOMMIT")


@pytest.fixture(scope="session")
def test_database_url():
    """Create a fresh clearance_test database, migrate it, and drop it afterwards."""
    admin = _admin_engine()
    try:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}" WITH (FORCE)'))
            conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    except Exception as exc:  # no server, wrong credentials, etc.
        admin.dispose()
        pytest.skip(f"database not reachable ({type(exc).__name__}); run `make up` first")

    url = make_url(settings.database_url).set(database=TEST_DB_NAME)
    original = settings.database_url
    # migrations/env.py reads settings.database_url at run time
    settings.database_url = url.render_as_string(hide_password=False)
    try:
        command.upgrade(Config("alembic.ini"), "head")
        yield settings.database_url
    finally:
        settings.database_url = original
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}" WITH (FORCE)'))
        admin.dispose()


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
