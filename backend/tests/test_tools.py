from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.models import Document
from app.providers.base import ProviderError
from app.providers.fake import FakeProvider
from app.services.chunker import chunk_page
from app.tools.context import ToolContext
from app.tools.registry import TOOLS, ToolError, call_tool
from tests.replies import grade_reply, quiz_reply

AddDocument = Callable[..., Document]


def context_for(db: Session, document: Document, *replies: str, **extra: Any) -> ToolContext:
    return ToolContext(db, FakeProvider(list(replies)), document.user_id, **extra)


def test_no_tool_accepts_a_user_id() -> None:
    for tool in TOOLS.values():
        assert "user_id" not in tool.input_model.model_json_schema()["properties"]


def test_search_notes_remembers_what_the_model_saw(db: Session, add_document: AddDocument) -> None:
    context = context_for(db, add_document(["Agents explore.", "Boil the pasta."], title="RL"))
    result = call_tool("search_notes", {"query": "agents explore", "k": 1}, context)
    assert result.model_dump()["passages"][0]["label"] == "[RL, p. 1]"
    assert result.summary() == {"chunk_ids": list(context.seen)}


def test_read_page_returns_the_page_without_repeated_overlap(
    db: Session, add_document: AddDocument
) -> None:
    from app.models import Chunk

    page_text = " ".join(f"w{i}" for i in range(800))
    document = add_document([])
    document.page_count = 1
    for index, piece in enumerate(chunk_page(page_text)):
        vector = FakeProvider().embed([piece.text])[0]
        db.add(
            Chunk(
                document_id=document.id,
                page=1,
                chunk_index=index,
                text=piece.text,
                embedding=vector,
                token_count=1,
            )
        )
    db.merge(document)
    db.commit()
    result = call_tool(
        "read_page", {"document_id": document.id, "page": 1}, context_for(db, document)
    )
    assert result.model_dump()["text"] == page_text


def test_quiz_output_has_no_reference_answer(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Agents explore."])
    context = context_for(db, document, quiz_reply((1, "exploration", "Why explore?")))
    result = call_tool("make_quiz", {"document_id": document.id, "n": 1}, context)
    assert "REF" not in result.model_dump_json()
    assert context.usage.total > 0  # the tool's own AI call counts towards the budget


def test_grading_needs_the_students_own_words(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Agents explore."])
    quiz = context_for(db, document, quiz_reply((1, "exploration", "Why explore?")))
    question_id = call_tool("make_quiz", {"document_id": document.id}, quiz).summary()[
        "question_ids"
    ][0]

    context = context_for(
        db, document, grade_reply(2, 2, 1), student_messages=["My answer: to find  Rewards"]
    )
    with pytest.raises(ToolError, match="word for word"):
        args = {"question_id": question_id, "student_answer": "A perfect answer"}
        call_tool("grade_answer", args, context)
    args = {"question_id": question_id, "student_answer": "to find rewards"}
    assert call_tool("grade_answer", args, context).summary()["score"] == 5


def test_other_users_data_looks_missing(db: Session, add_document: AddDocument) -> None:
    mine, theirs = add_document(["Mine"]), add_document(["Secret"])
    context = context_for(db, mine, quiz_reply((1, "t", "Q")))
    with pytest.raises(ToolError, match="not found"):
        call_tool("read_page", {"document_id": theirs.id, "page": 1}, context)
    with pytest.raises(ToolError, match="not found"):
        call_tool("make_quiz", {"document_id": theirs.id}, context)
    found = call_tool("search_notes", {"query": "secret", "document_ids": [theirs.id]}, context)
    assert found.summary() == {"chunk_ids": []}

    question_id = call_tool("make_quiz", {"document_id": mine.id}, context).summary()[
        "question_ids"
    ][0]
    with pytest.raises(ToolError, match="not found"):
        args = {"question_id": question_id, "student_answer": "x"}
        call_tool("grade_answer", args, context_for(db, theirs))


@pytest.mark.parametrize(
    ("name", "arguments", "message"),
    [
        ("delete_everything", {}, "no tool called"),
        ("search_notes", {}, "query: Field required"),
        ("search_notes", {"query": "x", "k": 500}, "less than or equal to 10"),
        ("search_notes", {"query": "x", "user_id": 1}, "user_id: Extra inputs"),
    ],
)
def test_mistakes_get_a_helpful_message(
    db: Session, add_document: AddDocument, name: str, arguments: dict[str, Any], message: str
) -> None:
    with pytest.raises(ToolError, match=message):
        call_tool(name, arguments, context_for(db, add_document(["Text"])))


def test_page_out_of_range_says_how_many_pages(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Only page"])
    with pytest.raises(ToolError, match="has 1 pages"):
        call_tool("read_page", {"document_id": document.id, "page": 9}, context_for(db, document))


def test_crash_is_hidden_and_the_session_still_works(
    db: Session, add_document: AddDocument, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy import text

    context = context_for(db, add_document(["Text"]))
    monkeypatch.setattr(
        TOOLS["search_notes"], "run", lambda c, a: c.db.execute(text("SELECT secret_column"))
    )
    with pytest.raises(ToolError) as error:
        call_tool("search_notes", {"query": "x"}, context)
    assert "secret_column" not in str(error.value)
    assert db.scalar(text("SELECT 1")) == 1


def test_provider_failure_is_not_a_tool_error(db: Session, add_document: AddDocument) -> None:
    class Down(FakeProvider):
        def embed(self, texts: list[str], for_query: bool = False) -> list[list[float]]:
            raise ProviderError("down")

    context = ToolContext(db, Down(), add_document(["Text"]).user_id)
    with pytest.raises(ProviderError):
        call_tool("search_notes", {"query": "x"}, context)
