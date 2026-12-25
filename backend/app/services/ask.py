"""The baseline: one search, one prompt, one answer. The agent has to beat this."""

import time
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import QueryLog
from app.providers.base import LLMProvider, Usage
from app.services.citations import ModelAnswer, can_retry, check_citations, find_problem
from app.services.prompts import ASK_RULES, CITATION_REJECTED, REFUSAL, ask_prompt
from app.services.search import SearchHit, search
from app.tracing import Span, TracedProvider, Tracer, get_tracer

REFUSAL_MESSAGE = "I couldn't find that in your documents."


@dataclass
class AskResult:
    answer: str
    cited: list[SearchHit]
    refused: bool
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    # For the evaluation only. Not saved in the database or sent to the student.
    model_answers: list[ModelAnswer]  # two if the first one was rejected
    shown: list[SearchHit]
    trace_id: str | None = None


def answer_question(
    db: Session,
    provider: LLMProvider,
    user_id: int,
    question: str,
    document_ids: list[int] | None = None,
    tracer: Tracer | None = None,
) -> AskResult:
    with (tracer or get_tracer()).start("span", "ask", user_id, question) as span:
        result = _answer(db, provider, user_id, question, document_ids, span)
        span.record({"answer": result.answer, "refused": result.refused})
        result.trace_id = span.trace_id
    _log(db, user_id, question, result)
    return result


def _answer(
    db: Session,
    provider: LLMProvider,
    user_id: int,
    question: str,
    document_ids: list[int] | None,
    span: Span,
) -> AskResult:
    start = time.perf_counter()
    provider = TracedProvider(provider, span)
    with span.child("retriever", "search") as search_span:
        hits = search(db, provider, user_id, question, k=5, document_ids=document_ids)
        search_span.record({"chunk_ids": [hit.chunk_id for hit in hits]})
    # Hand the database connection back, so a slow AI reply doesn't keep one busy.
    db.commit()

    usage = Usage()
    model_answers: list[ModelAnswer] = []

    def generate(prompt: str) -> str:
        reply = provider.generate(prompt, system=ASK_RULES)
        usage.add(reply)
        model_answers.append(ModelAnswer(reply.text, find_problem(reply.text, hits)))
        return reply.text

    if hits:
        prompt = ask_prompt(question, hits)
        text = generate(prompt)
        while can_retry(model_answers):
            text = generate(f"{prompt}\n\n{CITATION_REJECTED}")
    else:
        text = REFUSAL  # nothing to read, so don't pay for a call
        model_answers.append(ModelAnswer(text, "nothing_found"))

    answer, cited = check_citations(text, hits)
    # An answer without a real source is treated as a refusal: the student couldn't check it.
    refused = model_answers[-1].problem is not None
    if refused:
        answer, cited = REFUSAL_MESSAGE, []

    return AskResult(
        answer=answer,
        cited=cited,
        refused=refused,
        prompt_tokens=usage.prompt_tokens,
        completion_tokens=usage.completion_tokens,
        latency_ms=round((time.perf_counter() - start) * 1000),
        model_answers=model_answers,
        shown=hits,
    )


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
