"""Shared test setup. Tests run against a real Postgres, in a database of their own."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.config import settings

# Switch databases before app.db is imported, because that is when the engine is created.
DEV_DATABASE_URL = settings.database_url
TEST_DATABASE = "studypilot_test"
settings.postgres_db = TEST_DATABASE


@pytest.fixture(scope="session", autouse=True)
def test_database() -> None:
    """Start every test run with an empty database."""
    # CREATE and DROP DATABASE can't run inside a transaction, hence AUTOCOMMIT.
    admin = create_engine(DEV_DATABASE_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {TEST_DATABASE}"))
    admin.dispose()


@pytest.fixture
def client() -> Iterator[TestClient]:
    from app.main import app

    # raise_server_exceptions=False returns a 500 response, as a real client would see it.
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
