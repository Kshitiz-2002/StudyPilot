"""Turn an uploaded PDF into searchable chunks. Runs in the background after an upload."""

import logging
from pathlib import Path

from sqlalchemy import update

from app.db import SessionLocal
from app.models import Chunk, Document
from app.providers import get_provider
from app.providers.base import LLMProvider, ProviderError
from app.services.chunker import chunk_page
from app.services.pdf import PdfError, extract_pages

logger = logging.getLogger(__name__)


def ingest_document(document_id: int, path: Path, provider: LLMProvider | None = None) -> None:
    """pending -> processing -> ready or failed. Always deletes the PDF at the end."""
    try:
        _set_status(document_id, "processing")
        page_count, chunks = _build_chunks(document_id, path, provider or get_provider())
        _save_ready(document_id, page_count, chunks)
        logger.info("Document %s ready: %s chunks", document_id, len(chunks))
    except PdfError as exc:
        _set_status(document_id, "failed", str(exc))
    except ProviderError as exc:
        logger.error("Document %s failed: %s", document_id, exc)
        _set_status(document_id, "failed", "The AI service was unavailable. Upload it again.")
    except Exception:
        # Nobody is waiting for this task, so an unlogged error would vanish.
        logger.exception("Document %s failed unexpectedly", document_id)
        _set_status(document_id, "failed", "Something went wrong while reading this file.")
    finally:
        path.unlink(missing_ok=True)


def _build_chunks(document_id: int, path: Path, provider: LLMProvider) -> tuple[int, list[Chunk]]:
    pages = extract_pages(path)
    pieces = [
        (page_number, chunk)
        for page_number, text in enumerate(pages, start=1)
        for chunk in chunk_page(text)
    ]
    vectors = provider.embed([chunk.text for _, chunk in pieces])
    chunks = [
        Chunk(
            document_id=document_id,
            page=page_number,
            chunk_index=index,
            text=chunk.text,
            token_count=chunk.token_count,
            embedding=vector,
        )
        for index, ((page_number, chunk), vector) in enumerate(zip(pieces, vectors, strict=True))
    ]
    return len(pages), chunks


def _save_ready(document_id: int, page_count: int, chunks: list[Chunk]) -> None:
    with SessionLocal() as db:
        # Locking the row stops a delete from slipping in between this check and the insert.
        document = db.get(Document, document_id, with_for_update=True)
        if document is None:
            return  # the user deleted it while we were working
        # One transaction: either everything is saved, or nothing is.
        db.add_all(chunks)
        document.page_count = page_count
        document.status = "ready"
        db.commit()


def _set_status(document_id: int, status: str, error: str | None = None) -> None:
    with SessionLocal() as db:
        db.execute(
            update(Document).where(Document.id == document_id).values(status=status, error=error)
        )
        db.commit()


def fail_interrupted_documents() -> None:
    """At startup: background tasks die with the process, so unfinished work never resumes."""
    with SessionLocal() as db:
        db.execute(
            update(Document)
            .where(Document.status.in_(["pending", "processing"]))
            .values(status="failed", error="The server restarted. Upload it again.")
        )
        db.commit()
