"""Database connection: one shared engine, and one short-lived session per request."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

engine = create_engine(
    settings.database_url,
    # Connections in the pool go stale if Postgres restarts, so test each one before use.
    pool_pre_ping=True,
    # Give up after 3 seconds if the database can't be reached.
    connect_args={"connect_timeout": 3},
)

SessionLocal = sessionmaker(bind=engine)


def get_db() -> Iterator[Session]:
    """Give a route a session, and close it when the request ends."""
    with SessionLocal() as session:
        yield session
