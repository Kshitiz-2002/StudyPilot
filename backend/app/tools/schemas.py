"""What goes in and out of each tool.

The input models double as documentation: their JSON schema is what the model reads when it
decides how to call a tool. There is no user id in any of them, on purpose.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.services.quiz import Difficulty, Rubric


class ToolInput(BaseModel):
    # An unknown field is an error, so a model that tries {"user_id": 7} is told it can't.
    model_config = ConfigDict(extra="forbid")


class ToolOutput(BaseModel):
    def summary(self) -> dict[str, Any]:
        """What the trace stores: ids and numbers, never document text."""
        return {}


class SearchNotesInput(ToolInput):
    query: str = Field(min_length=1, max_length=1000, description="What to look for")
    document_ids: list[int] | None = Field(
        None,
        description="Leave out to search everything. Only use it when the student names a "
        "document, because titles don't show everything a document covers",
    )
    k: int = Field(5, ge=1, le=10, description="How many passages to return")


class Passage(BaseModel):
    chunk_id: int
    document_id: int
    page: int
    label: str = Field(description="Copy this exactly to cite the passage")
    text: str


class SearchNotesOutput(ToolOutput):
    passages: list[Passage]

    def summary(self) -> dict[str, Any]:
        return {"chunk_ids": [p.chunk_id for p in self.passages]}


class ReadPageInput(ToolInput):
    document_id: int
    page: int = Field(ge=1)


class ReadPageOutput(ToolOutput):
    label: str = Field(description="Copy this exactly to cite the page")
    text: str
    chunk_ids: list[int]

    def summary(self) -> dict[str, Any]:
        return {"chunk_ids": self.chunk_ids}


class MakeQuizInput(ToolInput):
    document_id: int
    topic: str | None = Field(None, max_length=200, description="Leave out for the whole document")
    n: int = Field(3, ge=1, le=10, description="How many questions")
    difficulty: Difficulty = "medium"


class QuizItem(BaseModel):
    question_id: int
    topic: str
    question: str


class MakeQuizOutput(ToolOutput):
    questions: list[QuizItem]

    def summary(self) -> dict[str, Any]:
        return {"question_ids": [q.question_id for q in self.questions]}


class GradeAnswerInput(ToolInput):
    question_id: int
    student_answer: str = Field(
        min_length=1, max_length=5000, description="Copied word for word from the student"
    )


class GradeAnswerOutput(ToolOutput):
    question_id: int
    score: int = Field(description="0 to 5")
    rubric_breakdown: Rubric
    feedback: str

    def summary(self) -> dict[str, Any]:
        return {"question_id": self.question_id, "score": self.score}


class GetWeakTopicsInput(ToolInput):
    limit: int = Field(5, ge=1, le=10)


class WeakTopic(BaseModel):
    topic: str
    mastery: float = Field(description="0 to 1, from graded answers")
    attempts: int


class GetWeakTopicsOutput(ToolOutput):
    topics: list[WeakTopic] = Field(description="Weakest first. Empty if nothing is graded yet")

    def summary(self) -> dict[str, Any]:
        return {"topics": [t.topic for t in self.topics]}
