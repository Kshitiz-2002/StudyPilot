"""Save what the agent did. Each step is committed at once, so a crash still leaves a trace."""

import time
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import not_found
from app.models import AgentRun, AgentStep
from app.providers.base import Usage
from app.services.search import SearchHit


class Trace:
    def __init__(self, db: Session, user_id: int, conversation_id: UUID, message: str) -> None:
        self.db = db
        self.run = AgentRun(user_id=user_id, conversation_id=conversation_id, message=message)
        db.add(self.run)
        db.commit()
        self._started = self._step_started = time.perf_counter()
        self._tokens_before = Usage()
        self._steps = 0

    def add_step(
        self,
        usage: Usage,
        tool_name: str | None = None,
        tool_input: dict[str, Any] | None = None,
        result_summary: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        self._steps += 1
        now = time.perf_counter()
        self.db.add(
            AgentStep(
                run_id=self.run.id,
                step_index=self._steps,
                tool_name=tool_name,
                tool_input=tool_input,
                result_summary=result_summary,
                error=error,
                # `usage` counts the whole run, so this step's share is the difference.
                prompt_tokens=usage.prompt_tokens - self._tokens_before.prompt_tokens,
                completion_tokens=usage.completion_tokens - self._tokens_before.completion_tokens,
                latency_ms=round((now - self._step_started) * 1000),
            )
        )
        self.db.commit()
        self._tokens_before = Usage(usage.prompt_tokens, usage.completion_tokens)
        self._step_started = now

    def finish(self, usage: Usage, answer: str, cited: list[SearchHit], stop_reason: str) -> None:
        self.run.answer = answer
        self.run.cited_chunk_ids = [hit.chunk_id for hit in cited]
        self.run.stop_reason = stop_reason
        self.run.prompt_tokens = usage.prompt_tokens
        self.run.completion_tokens = usage.completion_tokens
        self.run.latency_ms = round((time.perf_counter() - self._started) * 1000)
        self.db.commit()


def get_run(db: Session, user_id: int, run_id: int) -> tuple[AgentRun, list[AgentStep]]:
    run = db.scalar(select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == user_id))
    if run is None:
        raise not_found("run", run_id)
    steps = select(AgentStep).where(AgentStep.run_id == run_id).order_by(AgentStep.step_index)
    return run, list(db.scalars(steps))


def earlier_runs(
    db: Session, user_id: int, conversation_id: UUID, limit: int = 6
) -> list[AgentRun]:
    """The last few finished turns of a conversation, oldest first."""
    query = (
        select(AgentRun)
        .where(
            AgentRun.user_id == user_id,
            AgentRun.conversation_id == conversation_id,
            AgentRun.answer.is_not(None),
        )
        .order_by(AgentRun.id.desc())
        .limit(limit)
    )
    return list(db.scalars(query))[::-1]
