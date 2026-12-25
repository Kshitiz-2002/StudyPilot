import json
from collections.abc import Callable

import pytest
from sqlalchemy.orm import Session

from app.models import Document
from app.providers.base import Usage
from app.providers.fake import FakeProvider
from app.services.quiz import Grade, QuizQuestion, generate_questions, grade
from app.services.structured import BadOutputError
from tests.replies import grade_reply, quiz_reply

AddDocument = Callable[..., Document]
QUESTION = QuizQuestion(question="Why explore?", reference_answer="To find better rewards.")


def test_score_is_the_sum_of_the_rubric() -> None:
    result = grade(FakeProvider([grade_reply(2, 1, 1)]), Usage(), QUESTION, "For rewards")
    assert result.score == 4


def test_bad_json_is_retried_once_and_both_calls_are_counted() -> None:
    usage = Usage()
    provider = FakeProvider(["Sure! Score: 5/5", grade_reply(1, 1, 1)])
    assert grade(provider, usage, QUESTION, "For rewards").score == 3
    assert "Your last reply was not valid" in provider.prompts[1]
    assert usage.prompt_tokens == sum(len(p.split()) for p in provider.prompts)


@pytest.mark.parametrize("bad", ["not json", grade_reply(9, 1, 1), json.dumps({"rubric": {}})])
def test_two_bad_replies_are_an_error(bad: str) -> None:
    with pytest.raises(BadOutputError):
        grade(FakeProvider([bad, bad]), Usage(), QUESTION, "For rewards")


def test_grade_accepts_the_full_range() -> None:
    lowest = Grade.model_validate_json(grade_reply(0, 0, 0))
    highest = Grade.model_validate_json(grade_reply(2, 2, 1))
    assert (lowest.score, highest.score) == (0, 5)


def test_questions_keep_the_page_they_came_from(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Page one text.", "Page two text."])
    reply = quiz_reply((2, "  Q-Learning ", "What?"), (99, "made up", "From nowhere?"))
    questions = generate_questions(db, FakeProvider([reply]), Usage(), document, 2, "easy")
    # The question with source 99 is dropped, because there is no such source.
    assert [(q.page, q.topic) for q in questions] == [(2, "q-learning")]


def test_existing_topics_are_offered_for_reuse(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Some text."])
    provider = FakeProvider([quiz_reply((1, "bandits", "Q1")), quiz_reply((1, "bandits", "Q2"))])
    generate_questions(db, provider, Usage(), document, 1, "easy")
    generate_questions(db, provider, Usage(), document, 1, "easy")
    assert "bandits" not in provider.prompts[0]
    assert "bandits" in provider.prompts[1]
