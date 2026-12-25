"""Shared test setup. Tests run against a real Postgres, in a database of their own."""

from collections.abc import Callable, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import settings
from app.providers import get_provider
from app.providers.fake import FakeProvider

# Switch databases before app.db is imported, because that is when the engine is created.
DEV_DATABASE_URL = settings.database_url
TEST_DATABASE = "studypilot_test"
settings.postgres_db = TEST_DATABASE
# No test may call the real AI service.
settings.llm_provider = "fake"
settings.langfuse_public_key = None

from app.db import SessionLocal  # noqa: E402
from app.models import Chunk, Document, User  # noqa: E402
from app.rate_limit import llm_limiter  # noqa: E402


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(Path(__file__).resolve().parents[1] / "alembic.ini")


@pytest.fixture(scope="session", autouse=True)
def test_database(alembic_config: Config) -> None:
    """Start every test run with a new database, built by the real migrations."""
    # CREATE and DROP DATABASE can't run inside a transaction, hence AUTOCOMMIT.
    admin = create_engine(DEV_DATABASE_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {TEST_DATABASE}"))
    admin.dispose()
    command.upgrade(alembic_config, "head")


@pytest.fixture
def client() -> Iterator[TestClient]:
    from app.main import app

    # raise_server_exceptions=False returns a 500 response, as a real client would see it.
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


@pytest.fixture
def new_user(client: TestClient) -> Callable[[], dict[str, str]]:
    """Register a user with a unique email and return their auth header."""

    def register() -> dict[str, str]:
        body = {"email": f"{uuid4().hex}@example.com", "password": "correct horse"}
        response = client.post("/api/v1/auth/register", json=body)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return register


@pytest.fixture
def fake_provider(monkeypatch: pytest.MonkeyPatch) -> FakeProvider:
    """The provider the whole app uses in this test. Set .replies to script its answers."""
    from app import providers

    provider = FakeProvider()
    providers.get_provider.cache_clear()
    monkeypatch.setattr(providers, "FakeProvider", lambda: provider)
    return provider


@pytest.fixture(autouse=True)
def forget_shared_state() -> Iterator[None]:
    yield
    get_provider.cache_clear()
    llm_limiter.reset()


@pytest.fixture
def add_document() -> Callable[..., Document]:
    """Save a ready document directly, one string per page, without going through a PDF."""

    def add(pages: list[str], title: str = "Notes", user_id: int | None = None) -> Document:
        with SessionLocal() as db:
            if user_id is None:
                user = User(email=f"{uuid4().hex}@example.com", password_hash="unused")
                db.add(user)
                db.flush()
                user_id = user.id
            document = Document(
                user_id=user_id,
                title=title,
                filename=f"{title}.pdf",
                status="ready",
                page_count=len(pages),
            )
            db.add(document)
            db.flush()
            for index, page in enumerate(pages):
                vector = FakeProvider().embed([page])[0]
                db.add(
                    Chunk(
                        document_id=document.id,
                        page=index + 1,
                        chunk_index=index,
                        text=page,
                        embedding=vector,
                        token_count=len(page.split()),
                    )
                )
            db.commit()
            db.refresh(document)
            return document

    return add


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
