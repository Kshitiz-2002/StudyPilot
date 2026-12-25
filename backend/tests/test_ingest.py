from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.db import SessionLocal
from app.models import Chunk, Document, User
from app.providers.base import ProviderError
from app.providers.fake import FakeProvider
from app.services.ingest import fail_interrupted_documents, ingest_document
from tests.pdfs import make_pdf

DOCUMENTS = "/api/v1/documents"


@pytest.fixture
def pending() -> int:
    """A document row that is waiting to be ingested."""
    with SessionLocal() as db:
        user = User(email=f"{id(object())}-{db.scalar(text('SELECT random()'))}@x.com")
        user.password_hash = "unused"
        db.add(user)
        db.flush()
        document = Document(user_id=user.id, title="Notes", filename="notes.pdf")
        db.add(document)
        db.commit()
        return document.id


def write_pdf(tmp_path: Path, pages: list[str]) -> Path:
    path = tmp_path / "upload.pdf"
    path.write_bytes(make_pdf(pages))
    return path


def load(document_id: int) -> tuple[Document, list[Chunk]]:
    with SessionLocal() as db:
        chunks = select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.chunk_index)
        document = db.get(Document, document_id)
        assert document is not None
        return document, list(db.scalars(chunks))


def test_upload_becomes_ready(client: TestClient, new_user: Callable[[], dict[str, str]]) -> None:
    user = new_user()
    files = {"file": ("rl.pdf", make_pdf(["Agents learn.", "", "Rewards guide them."]))}
    document_id = client.post(DOCUMENTS, headers=user, files=files).json()["id"]

    # The test client runs background tasks before it returns.
    body = client.get(f"{DOCUMENTS}/{document_id}", headers=user).json()
    assert (body["status"], body["page_count"], body["error"]) == ("ready", 3, None)
    _, chunks = load(document_id)
    assert [(c.page, c.text) for c in chunks] == [(1, "Agents learn."), (3, "Rewards guide them.")]


def test_unreadable_pdf_fails_with_a_reason(pending: int, tmp_path: Path) -> None:
    path = write_pdf(tmp_path, [""])
    ingest_document(pending, path, FakeProvider())
    document, chunks = load(pending)
    assert document.status == "failed"
    assert "Scanned" in (document.error or "")
    assert chunks == []
    assert not path.exists()  # the PDF is removed even after a failure


def test_provider_failure_leaves_no_half_ingested_document(pending: int, tmp_path: Path) -> None:
    class BrokenProvider(FakeProvider):
        def embed(self, texts: list[str], for_query: bool = False) -> list[list[float]]:
            raise ProviderError("quota used up for key abc123")

    ingest_document(pending, write_pdf(tmp_path, ["Text"]), BrokenProvider())
    document, chunks = load(pending)
    assert (document.status, chunks) == ("failed", [])
    assert "abc123" not in (document.error or "")  # internal details stay in the log


def test_document_deleted_during_ingestion(pending: int, tmp_path: Path) -> None:
    class DeletingProvider(FakeProvider):
        def embed(self, texts: list[str], for_query: bool = False) -> list[list[float]]:
            with SessionLocal() as db:
                db.delete(db.get(Document, pending))
                db.commit()
            return super().embed(texts)

    ingest_document(pending, write_pdf(tmp_path, ["Text"]), DeletingProvider())
    with SessionLocal() as db:
        assert db.get(Document, pending) is None


def test_restart_marks_unfinished_documents_as_failed(pending: int) -> None:
    fail_interrupted_documents()
    document, _ = load(pending)
    assert document.status == "failed"
    assert "restarted" in (document.error or "")


def test_request_id_is_returned(client: TestClient) -> None:
    assert len(client.get("/api/v1/health").headers["x-request-id"]) == 12
