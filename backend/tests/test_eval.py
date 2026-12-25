import json

import pytest
from sqlalchemy.orm import Session

from app.providers.base import ProviderError
from app.providers.fake import FakeProvider
from app.tracing import Tracer
from eval.check_regression import find_regressions
from eval.compare_runs import compare
from eval.data import FOLDER, Question, load_corpus, load_questions
from eval.metrics import Report, Row, Summary, percentile, to_markdown
from eval.run_eval import evaluate
from tests.replies import final_answer, use_tool

QUESTIONS = load_questions(FOLDER / "questions.jsonl")


def report(**changes: float) -> Report:
    numbers = {
        "answerable": 8,
        "correct": 6,
        "cited_expected_page": 7,
        "wrong_refusals": 1,
        "unanswerable": 2,
        "right_refusals": 2,
        "cost_per_question": 0.01,
        "p50_ms": 1000,
        "p95_ms": 2000,
    }
    summary = Summary.model_validate(numbers | changes)
    return Report(
        model="m",
        date="d",
        questions=10,
        unreviewed_questions=0,
        failed_calls=0,
        systems={"baseline": summary, "agent": summary},
    )


def test_question_set_is_consistent() -> None:
    corpus = load_corpus()
    assert len({q.id for q in QUESTIONS}) == len(QUESTIONS) == 50
    for question in QUESTIONS:
        assert bool(question.expected_pages) == (question.kind != "none")
        for page in question.expected_pages:
            assert 1 <= page.page <= len(corpus[page.document])


def test_ci_questions_are_part_of_the_full_set() -> None:
    assert all(q in QUESTIONS for q in load_questions(FOLDER / "ci_questions.jsonl"))


def test_percentile() -> None:
    values = list(range(1, 101))
    assert (percentile(values, 50), percentile(values, 95), percentile([7], 95)) == (50, 95, 7)


def test_evaluate_scores_both_systems(db: Session) -> None:
    answerable = QUESTIONS[0]  # reinforcement_learning, page 1
    impossible = next(q for q in QUESTIONS if q.kind == "none")
    cited = "Rewards come late [reinforcement_learning, p. 1]."
    provider = FakeProvider(
        [
            cited,
            json.dumps({"correct": False, "reason": "Too vague."}),
            use_tool("search_notes", query="credit assignment problem"),
            final_answer(cited),
            json.dumps({"correct": True, "reason": "Fine."}),
            "The answer is 42.",  # no citation, so it gets one retry
            "Still 42.",  # and then becomes a refusal
            final_answer("NOT_IN_DOCUMENTS"),
        ]
    )
    result, rows = evaluate(db, provider, [answerable, impossible], Tracer())

    assert [(r.system, r.correct, r.refused) for r in rows] == [
        ("baseline", False, False),
        ("agent", True, False),
        ("baseline", None, True),
        ("agent", None, True),
    ]
    assert [r.refusal_reason for r in rows] == [None, None, "no_citation", "model_refused"]
    assert rows[2].model_answers[0].text == "The answer is 42."
    assert len(rows[0].shown_pages) == 5
    assert result.systems["agent"].cited_expected_page == 1
    assert result.systems["agent"].cost_per_question > 0
    assert "| Correct answers | 0/1 | 1/1 |" in to_markdown(result)
    assert "2 questions still need a human check" in to_markdown(result)


def test_failed_question_is_left_out_and_reported(db: Session) -> None:
    class DownOnce(FakeProvider):
        def generate(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            if not self.prompts:
                self.prompts.append("")
                raise ProviderError("quota")
            return super().generate(*args, **kwargs)

    none: list[Question] = [q for q in QUESTIONS if q.kind == "none"][:2]
    provider = DownOnce(["NOT_IN_DOCUMENTS", final_answer("NOT_IN_DOCUMENTS")])
    result, rows = evaluate(db, provider, none, Tracer())
    assert (result.questions, result.failed_calls, len(rows)) == (1, 1, 2)
    assert find_regressions(result, result)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, None),
        ({"correct": 5, "wrong_refusals": 2, "cost_per_question": 0.012}, None),  # within slack
        ({"correct": 4}, "correct fell from 6 to 4"),
        ({"right_refusals": 0}, "right_refusals fell"),
        ({"wrong_refusals": 3}, "wrong_refusals rose"),
        ({"cost_per_question": 0.013}, "cost per question rose"),
    ],
)
def test_regression_check(changes: dict[str, float], expected: str | None) -> None:
    problems = find_regressions(report(**changes), report())
    if expected is None:
        assert problems == []
    else:
        assert expected in problems[0]


def test_compare_runs_averages_and_lists_changes() -> None:
    def row(system: str, correct: bool, cost: float) -> Row:
        return Row.model_validate(
            {
                "question_id": "q1",
                "kind": "multi",
                "system": system,
                "answer": "",
                "refused": not correct,
                "correct": correct,
                "judge_reason": "",
                "cited_expected_page": correct,
                "cost": cost,
                "latency_ms": 100,
            }
        )

    first = [row("baseline", False, 0.01), row("agent", True, 0.02)]
    second = [row("baseline", True, 0.03), row("agent", True, 0.02)]
    text = compare([first, second])
    assert "| Correct, several pages | 0.5 of 1 (0.0 to 1.0) | 1.0 of 1 (1.0 to 1.0) |" in text
    assert "0.02000 (0.01000 to 0.03000)" in text
    assert "- q1, baseline: wrong" in text
    assert "q1, agent" not in text
    with pytest.raises(SystemExit):
        compare([first, second[:1]])
