from collections.abc import Callable
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from tests.replies import final_answer, quiz_reply, use_tool

from app.agent.loop import run_agent
from app.models import Document, QuizAttempt, QuizQuestion
from app.providers.base import Usage
from app.providers.fake import FakeProvider
from app.services.memory import record_attempt, topic_progress
from app.services.quiz import Grade, Rubric, generate_questions
from app.tools.context import ToolContext
from app.tools.registry import ToolError, call_tool

AddDocument = Callable[..., Document]


def make_question(db: Session, document: Document, topic: str) -> QuizQuestion:
    provider = FakeProvider([quiz_reply((1, topic, "Why?"))])
    return generate_questions(db, provider, Usage(), document, 1, "easy")[0]


def graded(score: int) -> Grade:
    accuracy = min(score, 2)
    completeness = min(score - accuracy, 2)
    rubric = Rubric(
        accuracy=accuracy, completeness=completeness, clarity=score - accuracy - completeness
    )
    return Grade(rubric=rubric, feedback="ok")


def test_mastery_moves_towards_recent_answers(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Text"])
    question = make_question(db, document, "bandits")
    record_attempt(db, question, "a", graded(5))
    assert topic_progress(db, document.user_id)[0].mastery == 1.0
    record_attempt(db, question, "b", graded(0))
    db.expire_all()
    row = topic_progress(db, document.user_id)[0]
    assert (row.mastery, row.attempts) == (pytest.approx(0.7), 2)


def test_weakest_topic_comes_first(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Text"])
    for topic, score in (("strong", 5), ("weak", 1), ("middling", 3)):
        record_attempt(db, make_question(db, document, topic), "a", graded(score))
    context = ToolContext(db, FakeProvider(), document.user_id)
    result = call_tool("get_weak_topics", {"limit": 2}, context)
    assert result.summary() == {"topics": ["weak", "middling"]}


def test_progress_survives_deleting_the_document(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Text"])
    user_id, question = document.user_id, make_question(db, document, "bandits")
    question_id = question.id
    record_attempt(db, question, "a", graded(2))
    db.delete(db.get(Document, document.id))
    db.commit()
    attempts = select(func.count()).where(QuizAttempt.question_id == question_id)
    assert db.scalar(attempts) == 0
    assert topic_progress(db, user_id)[0].topic == "bandits"


def test_failed_grading_saves_nothing(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Text"])
    question = make_question(db, document, "bandits")
    context = ToolContext(db, FakeProvider(["bad", "bad"]), document.user_id)
    with pytest.raises(ToolError, match="unusable reply"):
        call_tool("grade_answer", {"question_id": question.id, "student_answer": "a"}, context)
    assert topic_progress(db, document.user_id) == []


def test_agent_reports_weak_topics_without_a_citation(
    db: Session, add_document: AddDocument
) -> None:
    provider = FakeProvider([use_tool("get_weak_topics"), final_answer("Nothing is graded yet.")])
    result = run_agent(db, provider, add_document(["Text"]).user_id, "What to revise?", uuid4())
    assert result.run.stop_reason == "answered"


def test_progress_endpoint_starts_empty(
    client: TestClient, new_user: Callable[[], dict[str, str]]
) -> None:
    assert client.get("/api/v1/progress", headers=new_user()).json() == []
    assert client.get("/api/v1/progress").status_code == 401
