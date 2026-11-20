"""Database engine, sessions and the declarative base."""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from clearance.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base class for every table."""


def ping() -> None:
    """Raise if the database can't answer a trivial query."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
