"""Shapes of the JSON that goes in and out of the API."""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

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


class AgentRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    conversation_id: UUID | None = None


class TokenUsage(BaseModel):
    steps: int
    prompt_tokens: int
    completion_tokens: int


class AgentResponse(BaseModel):
    run_id: int
    conversation_id: UUID
    answer: str
    citations: list[Citation]
    refused: bool
    stop_reason: str
    usage: TokenUsage


class RunStep(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    step_index: int
    tool_name: str | None
    tool_input: dict[str, Any] | None
    result_summary: dict[str, Any] | None
    error: str | None
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int


class RunDetails(BaseModel):
    id: int
    message: str
    answer: str | None
    stop_reason: str | None
    latency_ms: int
    steps: list[RunStep]


class TopicProgress(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    topic: str
    mastery: float
    attempts: int


class TokenRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class NewToken(BaseModel):
    id: int
    name: str
    token: str


class TokenInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime
    last_used_at: datetime | None
