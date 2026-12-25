import re
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, UploadFile

from app.deps import CurrentUser, Db
from app.errors import AppError
from app.models import Document
from app.schemas import DocumentResponse, UploadResponse
from app.services.documents import get_document, list_documents
from app.services.ingest import ingest_document

MAX_UPLOAD_BYTES = 20 * 1024 * 1024

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", status_code=202)
def upload(
    file: UploadFile, user: CurrentUser, db: Db, background: BackgroundTasks
) -> UploadResponse:
    """Accept a PDF and return at once. Reading it happens in the background."""
    # The web server has saved the upload to a temporary file by now, so this is its real size.
    if (file.size or 0) > MAX_UPLOAD_BYTES:
        raise AppError(413, "file_too_large", "The file is larger than 20 MB.")
    # Look at the content: anyone can rename a file to .pdf.
    if file.file.read(5) != b"%PDF-":
        raise AppError(400, "not_a_pdf", "The file is not a PDF.")

    filename = file.filename or "document.pdf"
    document = Document(user_id=user.id, filename=filename, title=title_from(filename))
    db.add(document)
    db.commit()

    # A copy of our own, because the upload is deleted as soon as this request ends.
    file.file.seek(0)
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as copy:
        shutil.copyfileobj(file.file, copy)
    # Simple, but it runs inside this process: a restart loses it. A job queue would not.
    background.add_task(ingest_document, document.id, Path(copy.name))
    return UploadResponse(id=document.id, status=document.status)


@router.get("")
def list_all(user: CurrentUser, db: Db) -> list[DocumentResponse]:
    return [DocumentResponse.model_validate(d) for d in list_documents(db, user.id)]


@router.get("/{document_id}")
def get_one(document_id: int, user: CurrentUser, db: Db) -> DocumentResponse:
    return DocumentResponse.model_validate(get_document(db, user.id, document_id))


@router.delete("/{document_id}", status_code=204)
def delete(document_id: int, user: CurrentUser, db: Db) -> None:
    db.delete(get_document(db, user.id, document_id))
    db.commit()


def title_from(filename: str) -> str:
    """'week_3 [final].pdf' -> 'week 3 final'"""
    # Titles go inside citation labels like [title, p. 3], so they can't contain brackets.
    title = re.sub(r"[\[\]_\x00-\x1f]+", " ", Path(filename).stem)
    return " ".join(title.split())[:200] or "Untitled"
