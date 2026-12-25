from collections.abc import Callable
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.budget import Budget, Limits
from app.agent.loop import AgentResult, run_agent
from app.agent.trace import get_run
from app.models import AgentRun, AgentStep, Document
from app.providers.base import ProviderError, Usage
from app.providers.fake import FakeProvider
from tests.pdfs import make_pdf
from tests.replies import final_answer, grade_reply, quiz_reply, use_tool

AddDocument = Callable[..., Document]
PAGES = ["Agents explore to find rewards.", "Greedy agents exploit what they know."]


def ask(
    db: Session, document: Document, provider: FakeProvider, limits: Limits | None = None
) -> tuple[AgentResult, list[AgentStep]]:
    result = run_agent(db, provider, document.user_id, "Compare them", uuid4(), limits)
    return result, get_run(db, document.user_id, result.run.id)[1]


def test_several_searches_then_a_cited_answer(db: Session, add_document: AddDocument) -> None:
    document = add_document(PAGES, title="RL")
    provider = FakeProvider(
        [
            use_tool("search_notes", query="explore rewards", k=1),
            use_tool("read_page", document_id=document.id, page=2),
            final_answer("Exploring finds rewards [RL, p. 1]. Greedy exploits [RL, p. 2]."),
        ]
    )
    result, steps = ask(db, document, provider)

    assert result.run.stop_reason == "answered"
    assert [hit.page for hit in result.cited] == [1, 2]
    assert [step.tool_name for step in steps] == ["search_notes", "read_page", None]
    # The third prompt contains what the first two steps found.
    assert "Agents explore" in provider.prompts[2]
    assert "Greedy agents" in provider.prompts[2]


def test_trace_adds_up_and_holds_no_document_text(db: Session, add_document: AddDocument) -> None:
    document = add_document(PAGES, title="RL")
    replies = [use_tool("search_notes", query="rewards"), final_answer("Yes [RL, p. 1].")]
    result, steps = ask(db, document, FakeProvider(replies))
    assert sum(s.prompt_tokens for s in steps) == result.run.prompt_tokens > 0
    assert sum(s.completion_tokens for s in steps) == result.run.completion_tokens > 0
    assert "Agents explore" not in str([s.result_summary for s in steps])


def test_model_can_recover_from_a_tool_error(db: Session, add_document: AddDocument) -> None:
    document = add_document(PAGES, title="RL")
    provider = FakeProvider(
        [
            use_tool("read_page", document_id=document.id, page=900),
            use_tool("read_page", document_id=document.id, page=1),
            final_answer("Found it [RL, p. 1]."),
        ]
    )
    result, steps = ask(db, document, provider)
    assert result.run.stop_reason == "answered"
    assert steps[0].error == "Page 900 does not exist. The document has 2 pages."
    assert "The document has 2 pages" in provider.prompts[1]


@pytest.mark.parametrize(
    ("limits", "reason", "step_count"),
    [
        (Limits(steps=3), "max_steps", 3),
        (Limits(tokens=1), "token_budget", 1),
        (Limits(seconds=0), "timeout", 0),
    ],
)
def test_limits_end_a_run_that_never_answers(
    db: Session, add_document: AddDocument, limits: Limits, reason: str, step_count: int
) -> None:
    provider = FakeProvider([use_tool("search_notes", query="again")] * 20)
    result, steps = ask(db, add_document(PAGES), provider, limits)
    assert (result.run.stop_reason, len(steps)) == (reason, step_count)
    assert "couldn't finish" in (result.run.answer or "")


def test_three_errors_in_a_row_end_the_run(db: Session, add_document: AddDocument) -> None:
    provider = FakeProvider([use_tool("no_such_tool")] * 20)
    result, steps = ask(db, add_document(PAGES), provider)
    assert (result.run.stop_reason, len(steps)) == ("tool_errors", 3)


def test_a_success_resets_the_error_count() -> None:
    budget = Budget(Limits(steps=99))
    for failed in (True, True, False, True, True):
        budget.count_step(failed)
    assert budget.used_up(Usage()) is None


def test_invalid_replies_and_invalid_input_are_steps(
    db: Session, add_document: AddDocument
) -> None:
    not_json_input = '{"action": "use_tool", "tool_name": "search_notes", "tool_input": "{oops"}'
    provider = FakeProvider(
        ["hello", "hello again", not_json_input, final_answer("NOT_IN_DOCUMENTS")]
    )
    result, steps = ask(db, add_document(PAGES), provider)
    assert steps[0].error == "Your reply was not a valid action."
    assert "not valid JSON" in (steps[1].error or "")
    assert result.run.stop_reason == "refused"


def test_uncited_answer_is_sent_back(db: Session, add_document: AddDocument) -> None:
    provider = FakeProvider(
        [final_answer("Paris, obviously [Atlas, p. 1]."), final_answer("NOT_IN_DOCUMENTS")]
    )
    result, steps = ask(db, add_document(PAGES), provider)
    assert "cites no passage" in (steps[0].error or "")
    assert result.run.stop_reason == "refused"
    assert "Paris" not in (result.run.answer or "")
    assert [a.problem for a in result.model_answers] == ["invalid_citation", "model_refused"]


def test_one_retry_after_a_rejected_citation(db: Session, add_document: AddDocument) -> None:
    search = use_tool("search_notes", query="explore")
    good, bad = final_answer("Yes [RL, p. 1]."), final_answer("Yes [RL, p. 7].")
    document = add_document(PAGES, title="RL")

    assert ask(db, document, FakeProvider([search, bad, good]))[0].run.stop_reason == "answered"
    # Failed tools before it don't use up the retry.
    broken = use_tool("no_such_tool")
    result, _ = ask(db, document, FakeProvider([search, broken, broken, bad, good]))
    assert result.run.stop_reason == "answered"
    # A second rejection ends the run, as it does for /ask.
    result, steps = ask(db, document, FakeProvider([search, bad, bad, good]))
    assert (result.run.stop_reason, len(steps)) == ("refused", 3)
    assert result.model_answers[-1].problem == "invalid_citation"


def test_quiz_then_answer_in_one_conversation(db: Session, add_document: AddDocument) -> None:
    document = add_document(PAGES, title="RL")
    user_id, conversation = document.user_id, uuid4()
    provider = FakeProvider(
        [
            use_tool("make_quiz", document_id=document.id, n=1),
            quiz_reply((1, "exploration", "Why explore?")),
            final_answer("Here is your question: Why explore?"),
        ]
    )
    first = run_agent(db, provider, user_id, "Quiz me", conversation)
    assert first.run.stop_reason == "answered"

    question_id = get_run(db, user_id, first.run.id)[1][0].result_summary["question_ids"][0]  # type: ignore[index]
    provider.replies = [
        use_tool("grade_answer", question_id=question_id, student_answer="to find rewards"),
        grade_reply(2, 1, 1),
        final_answer("You scored 4 out of 5."),
    ]
    second = run_agent(db, provider, user_id, "To find rewards", conversation)
    assert second.run.answer == "You scored 4 out of 5."
    # The model was reminded of the conversation and of the question's id.
    prompt = provider.prompts[3]
    assert "Student: Quiz me" in prompt
    assert f"question_id {question_id}: Why explore?" in prompt


def test_conversations_are_private(db: Session, add_document: AddDocument) -> None:
    mine, theirs, shared_id = add_document(PAGES), add_document(PAGES), uuid4()
    refuse = final_answer("NOT_IN_DOCUMENTS")
    run_agent(db, FakeProvider([refuse]), theirs.user_id, "my secret plan", shared_id)
    provider = FakeProvider([refuse])
    run_agent(db, provider, mine.user_id, "hello", shared_id)
    assert "secret plan" not in provider.prompts[0]


def test_provider_failure_is_recorded(db: Session, add_document: AddDocument) -> None:
    class Down(FakeProvider):
        def generate(self, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
            raise ProviderError("down")

    document = add_document(PAGES)
    with pytest.raises(ProviderError):
        ask(db, document, Down())
    run = db.scalars(select(AgentRun).where(AgentRun.user_id == document.user_id)).one()
    assert run.stop_reason == "llm_error"


def test_agent_over_http(
    client: TestClient, new_user: Callable[[], dict[str, str]], fake_provider: FakeProvider
) -> None:
    user, stranger = new_user(), new_user()
    files = {"file": ("rl.pdf", make_pdf(PAGES))}
    client.post("/api/v1/documents", headers=user, files=files)
    fake_provider.replies = [
        use_tool("search_notes", query="explore rewards"),
        final_answer("For rewards [rl, p. 1]."),
    ]
    body = client.post("/api/v1/agent", headers=user, json={"message": "Why explore?"}).json()
    assert body["stop_reason"] == "answered"
    assert body["citations"][0]["page"] == 1
    assert body["usage"]["steps"] == 1  # one tool call; the final answer isn't counted

    url = f"/api/v1/agent/runs/{body['run_id']}"
    assert len(client.get(url, headers=user).json()["steps"]) == 2
    assert client.get(url, headers=stranger).status_code == 404
