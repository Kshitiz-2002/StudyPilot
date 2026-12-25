"""The agent: ask the model what to do, do it, show it the result, repeat."""

import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.actions import AgentAction
from app.agent.budget import Budget, Limits
from app.agent.trace import Trace, earlier_runs
from app.models import AgentRun, Document, QuizQuestion
from app.providers.base import LLMProvider, ProviderError
from app.services.ask import REFUSAL_MESSAGE
from app.services.citations import ModelAnswer, can_retry, check_citations, find_problem
from app.services.prompts import CITATION_REJECTED, agent_prompt, agent_step, agent_system_prompt
from app.services.search import SearchHit
from app.services.structured import BadOutputError, generate_json
from app.tools.context import ToolContext
from app.tools.registry import TOOLS, ToolError, call_tool
from app.tracing import Span, TracedProvider, Tracer, get_tracer

COULD_NOT_FINISH = "I couldn't finish this request. Try asking for one part at a time."

# Answers that report on these tools have no page to cite. Everything else must cite one.
NO_CITATION_NEEDED = {"make_quiz", "grade_answer", "get_weak_topics"}


@dataclass
class AgentResult:
    run: AgentRun
    cited: list[SearchHit]
    steps: int
    # For the evaluation only. Not saved in the database or sent to the student.
    model_answers: list[ModelAnswer]  # every final answer it tried, also the ones sent back
    shown: list[SearchHit]
    trace_id: str | None = None


def run_agent(
    db: Session,
    provider: LLMProvider,
    user_id: int,
    message: str,
    conversation_id: UUID,
    limits: Limits | None = None,
    tracer: Tracer | None = None,
) -> AgentResult:
    """Handle one message from the student."""
    with (tracer or get_tracer()).start(
        "agent", "agent run", user_id, message, session=str(conversation_id)
    ) as span:
        result = _run(db, provider, user_id, message, conversation_id, limits or Limits(), span)
        span.record({"answer": result.run.answer, "stop_reason": result.run.stop_reason})
        result.trace_id = span.trace_id
        return result


def _run(
    db: Session,
    provider: LLMProvider,
    user_id: int,
    message: str,
    conversation_id: UUID,
    limits: Limits,
    span: Span,
) -> AgentResult:
    provider = TracedProvider(provider, span)
    history = earlier_runs(db, user_id, conversation_id)
    conversation = [(run.message, run.answer or "") for run in history]
    documents, open_questions = _student_data(db, user_id)

    trace = Trace(db, user_id, conversation_id, message)
    budget = Budget(limits)
    context = ToolContext(
        db=db,
        provider=provider,
        user_id=user_id,
        student_messages=[said for said, _ in conversation] + [message],
    )
    system = agent_system_prompt(
        {name: (t.description, t.input_model.model_json_schema()) for name, t in TOOLS.items()}
    )
    steps: list[str] = []  # what the model sees of its own work so far
    tools_used: set[str] = set()
    model_answers: list[ModelAnswer] = []

    def finish(answer: str, cited: list[SearchHit], reason: str) -> AgentResult:
        trace.finish(context.usage, answer, cited, reason)
        return AgentResult(
            trace.run, cited, budget.steps, model_answers, list(context.seen.values())
        )

    def record(call: str, result: str, failed: bool = False) -> None:
        budget.count_step(failed)
        steps.append(agent_step(budget.steps, call, result))

    try:
        while (stop_reason := budget.used_up(context.usage)) is None:
            prompt = agent_prompt(documents, open_questions, conversation, message, steps)
            try:
                action = generate_json(provider, context.usage, prompt, AgentAction, system)
            except BadOutputError:
                error = "Your reply was not a valid action."
                trace.add_step(context.usage, error=error)
                record("invalid reply", error, failed=True)
                continue

            if action.action == "answer":
                shown = list(context.seen.values())
                answer, cited = check_citations(action.answer, shown)
                problem = find_problem(action.answer, shown)
                if answer and problem != "model_refused" and tools_used & NO_CITATION_NEEDED:
                    problem = None
                model_answers.append(ModelAnswer(action.answer, problem))
                if problem is None:
                    trace.add_step(context.usage)
                    return finish(answer, cited, "answered")
                if not can_retry(model_answers):
                    trace.add_step(context.usage)
                    return finish(REFUSAL_MESSAGE, [], "refused")
                trace.add_step(context.usage, error=CITATION_REJECTED)
                # Not counted as an error in a row: this has its own limit, and the retry must
                # not be lost because tools failed before it.
                record("answer", CITATION_REJECTED)
                continue

            arguments: dict[str, Any] | None = None
            try:
                arguments = _parse_input(action.tool_input)
                with span.child("tool", action.tool_name, arguments) as tool_span:
                    output = call_tool(action.tool_name, arguments, context)
                    tool_span.record(output.summary())
            except ToolError as exc:
                # The model sees what went wrong and can correct itself on the next turn.
                trace.add_step(context.usage, action.tool_name, arguments, error=str(exc))
                record(f"{action.tool_name}({action.tool_input})", f"Error: {exc}", failed=True)
            else:
                tools_used.add(action.tool_name)
                trace.add_step(context.usage, action.tool_name, arguments, output.summary())
                record(f"{action.tool_name}({action.tool_input})", output.model_dump_json())
    except ProviderError:
        finish(COULD_NOT_FINISH, [], "llm_error")
        raise  # becomes a 502 response

    return finish(COULD_NOT_FINISH, [], stop_reason)


def _parse_input(text: str) -> dict[str, Any]:
    try:
        arguments = json.loads(text or "{}")
    except json.JSONDecodeError as exc:
        raise ToolError(f"tool_input is not valid JSON: {exc}") from exc
    if not isinstance(arguments, dict):
        raise ToolError("tool_input must be a JSON object.")
    return arguments


def _student_data(db: Session, user_id: int) -> tuple[list[str], list[str]]:
    """What the model needs to know up front: which documents and quiz questions exist."""
    documents = db.scalars(
        select(Document)
        .where(Document.user_id == user_id, Document.status == "ready")
        .order_by(Document.id.desc())
        .limit(50)
    )
    questions = db.scalars(
        select(QuizQuestion)
        .where(QuizQuestion.user_id == user_id)
        .order_by(QuizQuestion.id.desc())
        .limit(10)
    )
    return (
        [f"document_id {d.id}: {d.title} ({d.page_count} pages)" for d in documents],
        [f"question_id {q.id}: {q.question}" for q in questions],
    )
