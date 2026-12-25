"""Ask the baseline and the agent the same questions, and compare them.

    cd backend
    python -m eval.run_eval                                   the full set
    python -m eval.run_eval --questions eval/ci_questions.jsonl --name ci

Needs a real AI provider. Writes eval/results/<name>.json, .md and _rows.jsonl.
"""

import argparse
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.agent.loop import run_agent
from app.db import SessionLocal
from app.providers import get_provider
from app.providers.base import LLMProvider, ProviderError
from app.services.ask import answer_question
from app.services.search import SearchHit
from app.services.structured import BadOutputError
from app.tracing import Tracer, cost, get_tracer
from eval.data import FOLDER, Question, load_questions, set_up_student
from eval.judge import judge
from eval.metrics import Report, Row, System, summarise, to_markdown

SYSTEMS: tuple[System, ...] = ("baseline", "agent")


def evaluate(
    db: Session,
    provider: LLMProvider,
    questions: list[Question],
    tracer: Tracer,
    pause: float = 0,
) -> tuple[Report, list[Row]]:
    user_id = set_up_student(db, provider)
    rows: list[Row] = []
    failed: set[str] = set()
    for question in questions:
        try:
            pair = [ask(db, provider, user_id, question, name, tracer) for name in SYSTEMS]
        except (ProviderError, BadOutputError) as exc:
            # A failed call says nothing about quality. Drop the question for both systems, so
            # they are still compared on the same set, and mark the report as incomplete.
            print(f"{question.id} failed: {type(exc).__name__}", file=sys.stderr)
            failed.add(question.id)
            if len(failed) >= 3 and not rows:
                raise  # nothing works, so stop wasting time
            continue
        rows += pair
        print(question.id, *(f"{row.system}: {verdict(row)}" for row in pair), sep="  ")
        time.sleep(pause)

    report = Report(
        model=provider.model,
        date=datetime.now(UTC).date().isoformat(),
        questions=len(rows) // len(SYSTEMS),
        unreviewed_questions=sum(q.review != "checked" for q in questions),
        failed_calls=len(failed),
        systems={name: summarise([r for r in rows if r.system == name]) for name in SYSTEMS},
    )
    return report, rows


def ask(
    db: Session,
    provider: LLMProvider,
    user_id: int,
    question: Question,
    system: System,
    tracer: Tracer,
) -> Row:
    """One question, one system, judged."""
    cited: list[SearchHit]
    if system == "baseline":
        result = answer_question(db, provider, user_id, question.question, tracer=tracer)
        answer, cited, refused = result.answer, result.cited, result.refused
        tokens = (result.prompt_tokens, result.completion_tokens)
        latency, trace_id = result.latency_ms, result.trace_id
        model_answers, shown = result.model_answers, result.shown
        refusal_reason = result.model_answers[-1].problem
    else:
        done = run_agent(db, provider, user_id, question.question, uuid4(), tracer=tracer)
        answer, cited = done.run.answer or "", done.cited
        # Running into a limit gives the student no answer either, so it counts as a refusal.
        refused = done.run.stop_reason != "answered"
        tokens = (done.run.prompt_tokens, done.run.completion_tokens)
        latency, trace_id = done.run.latency_ms, done.trace_id
        model_answers, shown = done.model_answers, done.shown
        if done.run.stop_reason == "refused":
            refusal_reason = done.model_answers[-1].problem
        else:
            refusal_reason = done.run.stop_reason if refused else None  # which limit ended it

    row = Row(
        question_id=question.id,
        kind=question.kind,
        system=system,
        answer=answer,
        refused=refused,
        correct=None,
        judge_reason="",
        cited_expected_page=None,
        cost=sum(cost(*tokens).values()),
        latency_ms=latency,
        refusal_reason=refusal_reason,
        model_answers=model_answers,
        shown_pages=list(dict.fromkeys(hit.label for hit in shown)),
    )
    if question.kind == "none":
        tracer.score(trace_id, "right_refusal", float(refused))
        return row

    expected = {(page.document, page.page) for page in question.expected_pages}
    row.cited_expected_page = any((hit.document_title, hit.page) in expected for hit in cited)
    if refused:
        row.correct, row.judge_reason = False, "refused"  # no need to pay a judge for this
    else:
        result_of_judge = judge(provider, question.question, question.expected_answer, answer)
        row.correct, row.judge_reason = result_of_judge.correct, result_of_judge.reason
    tracer.score(trace_id, "correct", float(row.correct))
    tracer.score(trace_id, "cited_expected_page", float(row.cited_expected_page))
    return row


def verdict(row: Row) -> str:
    if row.kind == "none":
        return f"right refusal ({row.refusal_reason})" if row.refused else "should have refused"
    return "correct" if row.correct else f"wrong ({row.refusal_reason or row.judge_reason})"


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare the baseline with the agent.")
    parser.add_argument("--questions", type=Path, default=FOLDER / "questions.jsonl")
    parser.add_argument("--name", default="full", help="name of the result files")
    parser.add_argument("--pause", type=float, default=0, help="seconds between questions")
    args = parser.parse_args()

    folder = FOLDER / "results"
    if (folder / f"{args.name}.json").exists():
        sys.exit(f"Results named {args.name!r} exist already. Choose another --name.")
    provider = get_provider()
    if provider.model == "fake":
        sys.exit("LLM_PROVIDER is fake. Its answers would make meaningless results.")

    tracer = get_tracer()
    with SessionLocal() as db:
        report, rows = evaluate(db, provider, load_questions(args.questions), tracer, args.pause)
    tracer.shutdown()

    folder.mkdir(exist_ok=True)
    (folder / f"{args.name}.json").write_text(report.model_dump_json(indent=2) + "\n")
    (folder / f"{args.name}.md").write_text(to_markdown(report), encoding="utf-8")
    (folder / f"{args.name}_rows.jsonl").write_text(
        "".join(row.model_dump_json() + "\n" for row in rows), encoding="utf-8"
    )
    print("\n" + to_markdown(report))


if __name__ == "__main__":
    main()
