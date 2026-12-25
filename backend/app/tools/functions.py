"""The tools. Each takes the context and a checked input, and returns a typed output."""

from sqlalchemy import select

from app.errors import AppError
from app.models import Chunk, Document
from app.services.chunker import join_chunks
from app.services.documents import get_document
from app.services.memory import record_attempt, topic_progress
from app.services.quiz import generate_questions, get_question, grade
from app.services.search import SearchHit, search
from app.tools.context import ToolContext
from app.tools.schemas import (
    GetWeakTopicsInput,
    GetWeakTopicsOutput,
    GradeAnswerInput,
    GradeAnswerOutput,
    MakeQuizInput,
    MakeQuizOutput,
    Passage,
    QuizItem,
    ReadPageInput,
    ReadPageOutput,
    SearchNotesInput,
    SearchNotesOutput,
    WeakTopic,
)


def search_notes(context: ToolContext, args: SearchNotesInput) -> SearchNotesOutput:
    hits = search(
        context.db,
        context.provider,
        context.user_id,
        args.query,
        k=args.k,
        document_ids=args.document_ids,
    )
    context.seen.update({hit.chunk_id: hit for hit in hits})
    return SearchNotesOutput(
        passages=[
            Passage(
                chunk_id=hit.chunk_id,
                document_id=hit.document_id,
                page=hit.page,
                label=hit.label,
                text=hit.text,
            )
            for hit in hits
        ]
    )


def read_page(context: ToolContext, args: ReadPageInput) -> ReadPageOutput:
    document = _ready_document(context, args.document_id)
    if args.page > (document.page_count or 0):
        raise AppError(
            404,
            "page_not_found",
            f"Page {args.page} does not exist. The document has {document.page_count} pages.",
        )
    chunks = list(
        context.db.scalars(
            select(Chunk)
            .where(Chunk.document_id == document.id, Chunk.page == args.page)
            .order_by(Chunk.chunk_index)
        )
    )
    if not chunks:
        raise AppError(404, "page_empty", f"Page {args.page} has no text.")
    hits = [SearchHit(c.id, document.id, document.title, c.page, c.text, 0.0) for c in chunks]
    context.seen.update({hit.chunk_id: hit for hit in hits})
    return ReadPageOutput(
        label=hits[0].label,
        text=join_chunks([c.text for c in chunks]),
        chunk_ids=[c.id for c in chunks],
    )


def make_quiz(context: ToolContext, args: MakeQuizInput) -> MakeQuizOutput:
    document = _ready_document(context, args.document_id)
    questions = generate_questions(
        context.db, context.provider, context.usage, document, args.n, args.difficulty, args.topic
    )
    # The reference answers stay out of this output, so the model can't give them away.
    return MakeQuizOutput(
        questions=[
            QuizItem(question_id=q.id, topic=q.topic, question=q.question) for q in questions
        ]
    )


def grade_answer(context: ToolContext, args: GradeAnswerInput) -> GradeAnswerOutput:
    question = get_question(context.db, context.user_id, args.question_id)
    _check_student_wrote_it(context, args.student_answer)
    result = grade(context.provider, context.usage, question, args.student_answer)
    record_attempt(context.db, question, args.student_answer, result)
    return GradeAnswerOutput(
        question_id=question.id,
        score=result.score,
        rubric_breakdown=result.rubric,
        feedback=result.feedback,
    )


def _ready_document(context: ToolContext, document_id: int) -> Document:
    document = get_document(context.db, context.user_id, document_id)
    if document.status != "ready":
        raise AppError(409, "document_not_ready", f"Document {document_id} is {document.status}.")
    return document


def _check_student_wrote_it(context: ToolContext, answer: str) -> None:
    """Stop a fooled model from grading an answer the student never gave."""
    if context.student_messages is None:
        return

    def squash(text: str) -> str:
        return " ".join(text.lower().split())

    if not any(squash(answer) in squash(message) for message in context.student_messages):
        raise AppError(
            400,
            "not_the_students_words",
            "student_answer must be copied word for word from the student's message.",
        )


def get_weak_topics(context: ToolContext, args: GetWeakTopicsInput) -> GetWeakTopicsOutput:
    rows = topic_progress(context.db, context.user_id, args.limit)
    return GetWeakTopicsOutput(
        topics=[
            WeakTopic(topic=row.topic, mastery=round(row.mastery, 2), attempts=row.attempts)
            for row in rows
        ]
    )
