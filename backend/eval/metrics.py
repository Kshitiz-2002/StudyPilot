"""Turn single results into the numbers we compare. No AI calls here."""

import math
from typing import Literal

from pydantic import BaseModel

from app.services.citations import ModelAnswer

System = Literal["baseline", "agent"]


class Row(BaseModel):
    """One question answered by one system."""

    question_id: str
    kind: Literal["single", "multi", "none"]
    system: System
    answer: str
    refused: bool
    correct: bool | None  # None for questions without an answer in the documents
    judge_reason: str
    cited_expected_page: bool | None
    cost: float  # US dollars
    latency_ms: int
    # Missing in results saved before these fields existed.
    refusal_reason: str | None = None
    model_answers: list[ModelAnswer] = []  # unchanged, with the reason each was not accepted
    shown_pages: list[str] = []  # what the model could read, best first for the baseline


class Summary(BaseModel):
    """Counts and not percentages, so that nobody forgets how small the set is."""

    answerable: int
    correct: int
    cited_expected_page: int
    wrong_refusals: int  # the answer was there, but the system refused
    unanswerable: int
    right_refusals: int
    cost_per_question: float
    p50_ms: int
    p95_ms: int


class Report(BaseModel):
    model: str
    date: str
    questions: int
    unreviewed_questions: int
    failed_calls: int  # above 0 means the run is incomplete
    systems: dict[System, Summary]


def summarise(rows: list[Row]) -> Summary:
    answerable = [row for row in rows if row.kind != "none"]
    unanswerable = [row for row in rows if row.kind == "none"]
    latencies = [row.latency_ms for row in rows]
    return Summary(
        answerable=len(answerable),
        correct=sum(bool(row.correct) for row in answerable),
        cited_expected_page=sum(bool(row.cited_expected_page) for row in answerable),
        wrong_refusals=sum(row.refused for row in answerable),
        unanswerable=len(unanswerable),
        right_refusals=sum(row.refused for row in unanswerable),
        cost_per_question=sum(row.cost for row in rows) / len(rows),
        p50_ms=percentile(latencies, 50),
        p95_ms=percentile(latencies, 95),
    )


def percentile(values: list[int], percent: int) -> int:
    """The smallest value that at least `percent` % of all values don't exceed."""
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * percent / 100) - 1]


def to_markdown(report: Report) -> str:
    lines = [
        f"Model `{report.model}`, {report.questions} questions, {report.date}.",
        "",
        "| Metric | Baseline | Agent |",
        "|---|---|---|",
    ]
    base, agent = report.systems["baseline"], report.systems["agent"]
    for name, count, total in (
        ("Correct answers", "correct", "answerable"),
        ("Cites an expected page", "cited_expected_page", "answerable"),
        ("Wrong refusals (lower is better)", "wrong_refusals", "answerable"),
        ("Right refusals", "right_refusals", "unanswerable"),
    ):
        cells = [f"{getattr(s, count)}/{getattr(s, total)}" for s in (base, agent)]
        lines.append(f"| {name} | {cells[0]} | {cells[1]} |")
    lines.append(
        f"| Cost per question | ${base.cost_per_question:.5f} | ${agent.cost_per_question:.5f} |"
    )
    lines.append(f"| Latency p50 | {base.p50_ms} ms | {agent.p50_ms} ms |")
    lines.append(f"| Latency p95 | {base.p95_ms} ms | {agent.p95_ms} ms |")
    if report.unreviewed_questions:
        lines += ["", f"{report.unreviewed_questions} questions still need a human check."]
    if report.failed_calls:
        lines += ["", f"**Incomplete:** {report.failed_calls} questions failed and are left out."]
    return "\n".join(lines) + "\n"
