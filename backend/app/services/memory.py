"""What we remember about a student: graded answers, and mastery of each topic."""

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import QuizAttempt, QuizQuestion, TopicMastery
from app.services.quiz import Grade

# How much one new answer counts against everything before it. Higher forgets faster.
NEW_ANSWER_WEIGHT = 0.3


def record_attempt(db: Session, question: QuizQuestion, student_answer: str, grade: Grade) -> None:
    """Save a graded answer and update the topic's mastery, in one transaction."""
    db.add(
        QuizAttempt(
            question_id=question.id,
            student_answer=student_answer,
            score=grade.score,
            rubric_breakdown=grade.rubric.model_dump(),
            feedback=grade.feedback,
        )
    )
    result = grade.score / 5
    new_row = insert(TopicMastery).values(
        user_id=question.user_id, topic=question.topic, mastery=result, attempts=1
    )
    # "Insert, or update if it exists" is one statement, so two answers graded at the same
    # moment can't overwrite each other's result.
    db.execute(
        new_row.on_conflict_do_update(
            index_elements=["user_id", "topic"],
            set_={
                "mastery": (1 - NEW_ANSWER_WEIGHT) * TopicMastery.mastery
                + NEW_ANSWER_WEIGHT * result,
                "attempts": TopicMastery.attempts + 1,
                "updated_at": func.now(),
            },
        )
    )
    db.commit()


def topic_progress(db: Session, user_id: int, limit: int | None = None) -> list[TopicMastery]:
    """The student's topics, weakest first."""
    query = (
        select(TopicMastery)
        .where(TopicMastery.user_id == user_id)
        .order_by(TopicMastery.mastery, TopicMastery.topic)
        .limit(limit)
    )
    return list(db.scalars(query))
