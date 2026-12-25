"""The baseline: one search, one prompt, one answer. The agent has to beat this."""

import time
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import QueryLog
from app.providers.base import Generation, LLMProvider
from app.services.citations import check_citations
from app.services.prompts import ASK_RULES, REFUSAL, ask_prompt
from app.services.search import SearchHit, search

REFUSAL_MESSAGE = "I couldn't find that in your documents."


@dataclass
class AskResult:
    answer: str
    cited: list[SearchHit]
    refused: bool
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int


def answer_question(
    db: Session,
    provider: LLMProvider,
    user_id: int,
    question: str,
    document_ids: list[int] | None = None,
) -> AskResult:
    start = time.perf_counter()
    hits = search(db, provider, user_id, question, k=5, document_ids=document_ids)
    # Hand the database connection back, so a slow AI reply doesn't keep one busy.
    db.commit()

    if hits:
        reply = provider.generate(ask_prompt(question, hits), system=ASK_RULES)
    else:
        reply = Generation(REFUSAL, 0, 0)  # nothing to read, so don't pay for a call

    answer, cited = check_citations(reply.text.strip(), hits)
    # An answer without a real source is treated as a refusal: the student couldn't check it.
    refused = REFUSAL in answer or not cited
    if refused:
        answer, cited = REFUSAL_MESSAGE, []

    result = AskResult(
        answer=answer,
        cited=cited,
        refused=refused,
        prompt_tokens=reply.prompt_tokens,
        completion_tokens=reply.completion_tokens,
        latency_ms=round((time.perf_counter() - start) * 1000),
    )
    _log(db, user_id, question, result)
    return result


def _log(db: Session, user_id: int, question: str, result: AskResult) -> None:
    db.add(
        QueryLog(
            user_id=user_id,
            question=question,
            answer=result.answer,
            cited_chunk_ids=[hit.chunk_id for hit in result.cited],
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            latency_ms=result.latency_ms,
        )
    )
    db.commit()
