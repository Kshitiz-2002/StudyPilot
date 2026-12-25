"""Shapes of the JSON that goes in and out of the API."""

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.services.search import Mode, SearchHit

# Lowercased so that Ana@x.com and ana@x.com are the same account.
Email = Annotated[
    str,
    Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254),
    AfterValidator(str.lower),
]


class RegisterRequest(BaseModel):
    email: Email
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UploadResponse(BaseModel):
    id: int
    status: str


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # can be built from a Document row

    id: int
    title: str
    filename: str
    status: str
    error: str | None
    page_count: int | None
    created_at: datetime


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    k: int = Field(default=5, ge=1, le=20)
    mode: Mode = "hybrid"
    document_ids: list[int] | None = None


class SearchResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    chunk_id: int
    document_id: int
    document_title: str
    page: int
    text: str
    score: float


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    document_ids: list[int] | None = None


class Citation(BaseModel):
    document_title: str
    page: int
    snippet: str

    @classmethod
    def from_hits(cls, hits: list[SearchHit]) -> list["Citation"]:
        """One citation per page, even when several chunks of that page were used."""
        by_page: dict[str, Citation] = {}
        for hit in hits:
            snippet = hit.text[:300] + ("..." if len(hit.text) > 300 else "")
            by_page.setdefault(
                hit.label, cls(document_title=hit.document_title, page=hit.page, snippet=snippet)
            )
        return list(by_page.values())


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]
    refused: bool
