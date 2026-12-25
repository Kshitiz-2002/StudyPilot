"""Load the questions and the sample notes they are about."""

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import Chunk, Document, User
from app.providers.base import LLMProvider
from app.services.chunker import chunk_page

FOLDER = Path(__file__).parent
EVAL_EMAIL = "eval@studypilot.invalid"


class Page(BaseModel):
    document: str
    page: int


class Question(BaseModel):
    id: str
    kind: Literal["single", "multi", "none"]  # "none": the documents don't contain the answer
    question: str
    expected_answer: str
    expected_pages: list[Page]
    review: str  # "needs human check" until a person has confirmed the question and answer


def load_questions(path: Path) -> list[Question]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Question.model_validate_json(line) for line in lines]


def load_corpus() -> dict[str, list[str]]:
    """Document title -> its pages. Page 1 is first in the list."""
    corpus = {}
    for path in sorted((FOLDER / "corpus").glob("*.txt")):
        parts = re.split(r"=== page \d+ ===\n", path.read_text(encoding="utf-8"))
        corpus[path.stem] = [part.strip() for part in parts[1:]]
    return corpus


def set_up_student(db: Session, provider: LLMProvider) -> int:
    """Create a fresh user who owns the sample notes, and return the user's id.

    Skips the PDF step, because reading PDFs is not what we measure here. Chunking, embedding
    and everything after it are the real thing.
    """
    db.execute(delete(User).where(User.email == EVAL_EMAIL))  # also deletes what they own
    user = User(email=EVAL_EMAIL, password_hash="cannot log in")
    db.add(user)
    db.flush()
    for title, pages in load_corpus().items():
        document = Document(
            user_id=user.id,
            title=title,
            filename=f"{title}.txt",
            status="ready",
            page_count=len(pages),
        )
        db.add(document)
        db.flush()
        pieces = [(n, piece) for n, text in enumerate(pages, 1) for piece in chunk_page(text)]
        vectors = provider.embed([piece.text for _, piece in pieces])
        for index, ((page, piece), vector) in enumerate(zip(pieces, vectors, strict=True)):
            db.add(
                Chunk(
                    document_id=document.id,
                    page=page,
                    chunk_index=index,
                    text=piece.text,
                    token_count=piece.token_count,
                    embedding=vector,
                )
            )
    db.commit()
    return user.id
