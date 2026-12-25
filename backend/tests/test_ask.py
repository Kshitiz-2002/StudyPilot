from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Document, QueryLog
from app.providers.base import ProviderError
from app.providers.fake import FakeProvider
from app.rate_limit import llm_limiter
from app.services.ask import answer_question
from tests.pdfs import make_pdf

ASK = "/api/v1/ask"
AddDocument = Callable[..., Document]


def test_answer_has_checked_citations_and_is_logged(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Agents explore to find rewards.", "Boil the pasta."], title="RL")
    provider = FakeProvider(["They look for rewards [RL, p. 1]. Also [Wikipedia, p. 5]."])

    result = answer_question(db, provider, document.user_id, "Why do agents explore?")

    assert result.answer == "They look for rewards [RL, p. 1]. Also."
    assert [(h.document_title, h.page) for h in result.cited] == [("RL", 1)]
    log = db.scalars(select(QueryLog).where(QueryLog.user_id == document.user_id)).one()
    assert log.cited_chunk_ids == [result.cited[0].chunk_id]
    assert log.prompt_tokens > 0


@pytest.mark.parametrize(
    ("reply", "problem"),
    [
        ("NOT_IN_DOCUMENTS", "model_refused"),
        ("Paris is the capital of France.", "no_citation"),
        ("Paris is the capital of France [Atlas, p. 5].", "invalid_citation"),
    ],
)
def test_refuses_and_says_why(
    db: Session, add_document: AddDocument, reply: str, problem: str
) -> None:
    document = add_document(["Agents explore."])
    result = answer_question(
        db, FakeProvider([reply, reply]), document.user_id, "Capital of France?"
    )
    assert result.refused
    assert "Paris" not in result.answer
    assert (result.model_answers[0].text, result.model_answers[0].problem) == (reply, problem)


def test_one_retry_after_a_rejected_citation(db: Session, add_document: AddDocument) -> None:
    document = add_document(["Agents explore."], title="RL")
    good, bad = "They explore [RL, p. 1].", "They explore [RL, p. 7]."

    provider = FakeProvider([bad, good])
    result = answer_question(db, provider, document.user_id, "What do agents do?")
    assert result.answer == good
    assert "rejected" in provider.prompts[1]
    # Both calls are paid for.
    single = answer_question(db, FakeProvider([good]), document.user_id, "What do agents do?")
    assert result.prompt_tokens > 2 * single.prompt_tokens
    assert result.completion_tokens > single.completion_tokens

    provider = FakeProvider([bad, bad, good])
    assert answer_question(db, provider, document.user_id, "What do agents do?").refused
    assert len(provider.prompts) == 2


def test_a_refusal_is_not_retried(db: Session, add_document: AddDocument) -> None:
    provider = FakeProvider(["NOT_IN_DOCUMENTS", "They explore [RL, p. 1]."])
    document = add_document(["Agents explore."], title="RL")
    assert answer_question(db, provider, document.user_id, "What do agents do?").refused
    assert len(provider.prompts) == 1


def test_no_documents_means_no_llm_call(db: Session, add_document: AddDocument) -> None:
    document = add_document([])
    provider = FakeProvider()
    assert answer_question(db, provider, document.user_id, "Anything?").refused
    assert provider.prompts == []


def test_upload_then_ask_over_http(
    client: TestClient, new_user: Callable[[], dict[str, str]], fake_provider: FakeProvider
) -> None:
    user = new_user()
    files = {"file": ("rl.pdf", make_pdf(["Intro.", "Agents explore to find rewards."]))}
    client.post("/api/v1/documents", headers=user, files=files)
    fake_provider.replies = ["For rewards [rl, p. 2]."]

    body = client.post(ASK, headers=user, json={"question": "Why explore?"}).json()

    assert body["refused"] is False
    assert body["citations"] == [
        {"document_title": "rl", "page": 2, "snippet": "Agents explore to find rewards."}
    ]


def test_too_many_requests_is_429_for_that_user_only(
    client: TestClient, new_user: Callable[[], dict[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(llm_limiter, "limit", 2)
    busy, other = new_user(), new_user()
    codes = [client.post(ASK, headers=busy, json={"question": "?"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert client.post(ASK, headers=other, json={"question": "?"}).status_code == 200


def test_provider_failure_is_502(
    client: TestClient,
    new_user: Callable[[], dict[str, str]],
    fake_provider: FakeProvider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise ProviderError("key xyz is over quota")

    monkeypatch.setattr(fake_provider, "embed", fail)
    response = client.post(ASK, headers=new_user(), json={"question": "?"})
    assert response.status_code == 502
    assert "xyz" not in response.text
