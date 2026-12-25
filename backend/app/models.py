"""Database tables. Every change here needs a matching migration in alembic/versions."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.config import settings


class Base(DeclarativeBase):
    # Lets each model say `Mapped[str]` and get TEXT, or `Mapped[datetime]` and get TIMESTAMPTZ.
    type_annotation_map = {str: Text, datetime: DateTime(timezone=True)}


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'processing', 'ready', 'failed')", name="ck_documents_status"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str]
    filename: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="pending")
    error: Mapped[str | None]  # only set when status is "failed"
    page_count: Mapped[int | None]  # unknown until the PDF has been read
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        # Also speeds up lookups by document_id, so that column needs no index of its own.
        UniqueConstraint("document_id", "chunk_index", name="uq_chunks_document_id_chunk_index"),
        # HNSW finds near vectors without comparing every row. vector_cosine_ops must match the
        # operator used in queries (<=>), or Postgres ignores the index.
        Index(
            "ix_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        # GIN maps each word to the rows that contain it, which is what keyword search needs.
        Index("ix_chunks_tsv", "tsv", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    page: Mapped[int]
    chunk_index: Mapped[int]
    text: Mapped[str]
    # Postgres computes this from `text`, so the two can never disagree.
    tsv: Mapped[str] = mapped_column(
        TSVECTOR, Computed("to_tsvector('english', text)", persisted=True)
    )
    embedding: Mapped[list[float]] = mapped_column(Vector(settings.embedding_dim))
    token_count: Mapped[int]


class QueryLog(Base):
    """One row per baseline /ask call. Not named Query, which SQLAlchemy already uses."""

    __tablename__ = "queries"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    question: Mapped[str]
    answer: Mapped[str]
    # Not a foreign key (Postgres can't do that inside arrays), so ids may outlive their chunks.
    cited_chunk_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer), server_default="{}")
    prompt_tokens: Mapped[int]
    completion_tokens: Mapped[int]
    latency_ms: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class QuizQuestion(Base):
    """A generated question. The reference answer stays on the server until it is used to grade."""

    __tablename__ = "quiz_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    page: Mapped[int]
    topic: Mapped[str]
    difficulty: Mapped[str]
    question: Mapped[str]
    reference_answer: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AgentRun(Base):
    """One message to the agent and what came of it."""

    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    conversation_id: Mapped[UUID] = mapped_column(index=True)
    message: Mapped[str]
    answer: Mapped[str | None]  # empty until the run ends
    cited_chunk_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer), server_default="{}")
    stop_reason: Mapped[str | None]  # empty while running
    prompt_tokens: Mapped[int] = mapped_column(server_default="0")
    completion_tokens: Mapped[int] = mapped_column(server_default="0")
    latency_ms: Mapped[int] = mapped_column(server_default="0")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AgentStep(Base):
    """The trace: one row per turn of the loop."""

    __tablename__ = "agent_steps"
    __table_args__ = (UniqueConstraint("run_id", "step_index", name="uq_agent_steps_run_id_step"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("agent_runs.id", ondelete="CASCADE"))
    step_index: Mapped[int]
    tool_name: Mapped[str | None]  # empty when the step was a final answer
    tool_input: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Ids and scores only. Copying document text here would keep it after a delete.
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None]
    prompt_tokens: Mapped[int]
    completion_tokens: Mapped[int]
    latency_ms: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"
    __table_args__ = (CheckConstraint("score BETWEEN 0 AND 5", name="ck_quiz_attempts_score"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("quiz_questions.id", ondelete="CASCADE"), index=True
    )
    student_answer: Mapped[str]
    score: Mapped[int]
    rubric_breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB)
    feedback: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class TopicMastery(Base):
    """How well a student knows a topic, from 0 to 1. Kept when a document is deleted."""

    __tablename__ = "topic_mastery"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    topic: Mapped[str] = mapped_column(primary_key=True)
    mastery: Mapped[float]
    attempts: Mapped[int]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AccessToken(Base):
    """A long-lived token for MCP clients. We keep only its hash."""

    __tablename__ = "access_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str]
    token_hash: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_used_at: Mapped[datetime | None]
    revoked_at: Mapped[datetime | None]
