"""Finding documents. Every lookup needs the owner, so nobody can forget to check it."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import not_found
from app.models import Document


def get_document(db: Session, user_id: int, document_id: int) -> Document:
    """Return the user's document, or raise 404 if it's missing or someone else's."""
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user_id)
    )
    if document is None:
        raise not_found("document", document_id)
    return document


def list_documents(db: Session, user_id: int) -> list[Document]:
    """Newest first."""
    query = select(Document).where(Document.user_id == user_id).order_by(Document.id.desc())
    return list(db.scalars(query))
