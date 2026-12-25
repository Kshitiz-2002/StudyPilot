"""Write practice questions and grade answers to them."""

from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError, not_found
from app.models import Chunk, Document, QuizQuestion
from app.providers.base import LLMProvider, Usage
from app.services.prompts import GRADE_RULES, QUIZ_RULES, grade_prompt, quiz_prompt
from app.services.search import search
from app.services.structured import generate_json

Difficulty = Literal["easy", "medium", "hard"]


class DraftQuestion(BaseModel):
    source_number: int
    topic: str = Field(min_length=1)
    question: str = Field(min_length=1)
    reference_answer: str = Field(min_length=1)


class QuizDraft(BaseModel):
    questions: list[DraftQuestion]


class Rubric(BaseModel):
    accuracy: int = Field(ge=0, le=2)
    completeness: int = Field(ge=0, le=2)
    clarity: int = Field(ge=0, le=1)


class Grade(BaseModel):
    rubric: Rubric
    feedback: str = Field(min_length=1)

    @property
    def score(self) -> int:
        """0 to 5. Added up here, so the total always matches its parts."""
        return self.rubric.accuracy + self.rubric.completeness + self.rubric.clarity


def generate_questions(
    db: Session,
    provider: LLMProvider,
    usage: Usage,
    document: Document,
    n: int,
    difficulty: Difficulty,
    topic: str | None = None,
) -> list[QuizQuestion]:
    """Write and save up to n questions about a document."""
    sources = _pick_sources(db, provider, document, n, topic)
    if not sources:
        raise AppError(404, "nothing_to_ask", "No text was found to write questions about.")

    known = select(QuizQuestion.topic).where(QuizQuestion.user_id == document.user_id).distinct()
    known_topics = sorted(db.scalars(known))
    prompt = quiz_prompt([c.text for c in sources], n, difficulty, topic, known_topics)
    draft = generate_json(provider, usage, prompt, QuizDraft, system=QUIZ_RULES)

    questions = [
        QuizQuestion(
            user_id=document.user_id,
            document_id=document.id,
            page=sources[item.source_number - 1].page,
            topic=normalise_topic(item.topic),
            difficulty=difficulty,
            question=item.question,
            reference_answer=item.reference_answer,
        )
        for item in draft.questions[:n]
        if 1 <= item.source_number <= len(sources)  # drop questions with an invented source
    ]
    if not questions:
        raise AppError(502, "no_questions", "No usable questions were written. Try again.")
    db.add_all(questions)
    db.commit()
    return questions


def _pick_sources(
    db: Session, provider: LLMProvider, document: Document, n: int, topic: str | None
) -> list[Chunk]:
    """The chunks that best match the topic, or chunks spread evenly over the document."""
    if topic:
        hits = search(
            db, provider, document.user_id, topic, k=max(n, 5), document_ids=[document.id]
        )
        return list(db.scalars(select(Chunk).where(Chunk.id.in_([h.chunk_id for h in hits]))))
    ids = list(
        db.scalars(
            select(Chunk.id).where(Chunk.document_id == document.id).order_by(Chunk.chunk_index)
        )
    )
    step = max(1, len(ids) // n)
    return list(
        db.scalars(select(Chunk).where(Chunk.id.in_(ids[::step][:n])).order_by(Chunk.chunk_index))
    )


def normalise_topic(topic: str) -> str:
    """'  Q-Learning ' and 'q-learning' are the same topic."""
    return " ".join(topic.lower().split())[:80]


def get_question(db: Session, user_id: int, question_id: int) -> QuizQuestion:
    question = db.scalar(
        select(QuizQuestion).where(QuizQuestion.id == question_id, QuizQuestion.user_id == user_id)
    )
    if question is None:
        raise not_found("question", question_id)
    return question


def grade(
    provider: LLMProvider, usage: Usage, question: QuizQuestion, student_answer: str
) -> Grade:
    """Compare an answer with the saved reference."""
    prompt = grade_prompt(question.question, question.reference_answer, student_answer)
    return generate_json(provider, usage, prompt, Grade, system=GRADE_RULES)
