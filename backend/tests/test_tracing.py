"""Tests with the real Langfuse client, but with spans caught in memory instead of sent."""

from collections.abc import Callable
from uuid import uuid4

import langfuse
import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from sqlalchemy.orm import Session

from app.agent.loop import run_agent
from app.config import settings
from app.models import Document
from app.providers.base import ProviderError
from app.providers.fake import FakeProvider
from app.services.ask import answer_question
from app.tracing import LangfuseTracer, Tracer, cost, get_tracer, shorten
from tests.replies import final_answer, use_tool

AddDocument = Callable[..., Document]


@pytest.fixture
def caught() -> tuple[LangfuseTracer, Callable[[], dict[str, str]]]:
    exporter = InMemorySpanExporter()
    client = langfuse.Langfuse(
        public_key=f"pk-{uuid4()}",
        secret_key="sk-test",
        base_url="http://127.0.0.1:1",
        tracer_provider=TracerProvider(),
        span_exporter=exporter,
    )

    def spans() -> dict[str, str]:
        client.flush()
        return {s.name: str(dict(s.attributes or {})) for s in exporter.get_finished_spans()}

    return LangfuseTracer(client), spans


def test_tracing_is_off_without_keys() -> None:
    get_tracer.cache_clear()
    assert type(get_tracer()) is Tracer


def test_ask_trace_has_ids_tokens_and_cost_but_no_document_text(
    db: Session, add_document: AddDocument, caught: tuple[LangfuseTracer, Callable]
) -> None:
    tracer, spans = caught
    document = add_document(["Agents explore to find rewards."], title="RL")
    provider = FakeProvider(["For rewards [RL, p. 1]."])
    result = answer_question(db, provider, document.user_id, "Why explore?", tracer=tracer)

    sent = spans()
    assert set(sent) == {"ask", "search", "embed", "generate"}
    assert str(result.cited[0].chunk_id) in sent["search"]
    assert "usage_details" in sent["generate"] and "cost_details" in sent["generate"]
    assert "Agents explore" not in str(sent)
    assert result.trace_id


def test_agent_trace_shows_every_call(
    db: Session, add_document: AddDocument, caught: tuple[LangfuseTracer, Callable]
) -> None:
    tracer, spans = caught
    document = add_document(["Agents explore to find rewards."], title="RL")
    replies = [
        use_tool("read_page", document_id=document.id, page=99),
        use_tool("search_notes", query="explore"),
        final_answer("For rewards [RL, p. 1]."),
    ]
    run_agent(db, FakeProvider(replies), document.user_id, "Why?", uuid4(), tracer=tracer)

    sent = spans()
    assert set(sent) == {"agent run", "generate AgentAction", "read_page", "search_notes", "embed"}
    assert "ToolError" in sent["read_page"]
    assert "chunk_ids" in sent["search_notes"]
    assert "Agents explore" not in str(sent)


def test_failure_is_marked_without_its_message(
    db: Session, add_document: AddDocument, caught: tuple[LangfuseTracer, Callable]
) -> None:
    class Down(FakeProvider):
        def generate(self, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
            raise ProviderError("secret key sk-123 rejected")

    tracer, spans = caught
    document = add_document(["Text"])
    with pytest.raises(ProviderError):
        answer_question(db, Down(), document.user_id, "Why?", tracer=tracer)
    sent = spans()
    assert "ProviderError" in sent["ask"]
    assert "sk-123" not in str(sent)


def test_long_text_is_cut_everywhere() -> None:
    result = shorten({"a": ["x" * 9999], "n": 3})
    assert len(result["a"][0]) < 510
    assert result["n"] == 3


def test_cost_uses_both_prices(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "input_price_per_million", 2.0)
    monkeypatch.setattr(settings, "output_price_per_million", 10.0)
    assert cost(500_000, 1_000_000) == {"input": 1.0, "output": 10.0}
