"""Watch what each AI request did: calls, tools, chunk ids, tokens, cost and time.

Two versions with the same methods. Without Langfuse keys, the plain classes below do nothing.

What we send: the question, the answer, tool inputs, chunk ids and numbers.
What we never send: prompts (they contain document text), passwords, tokens or emails.
"""

import logging
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel

from app.config import settings
from app.providers.base import Generation, LLMProvider

logger = logging.getLogger(__name__)

Kind = Literal["span", "agent", "tool", "generation", "retriever", "embedding"]
MAX_TEXT = 500  # characters of any text we send


class Span:
    """One timed piece of work. This version does nothing."""

    trace_id: str | None = None

    @contextmanager
    def child(self, kind: Kind, name: str, data: Any = None) -> Iterator["Span"]:
        yield self

    def record(self, output: Any = None, error: str | None = None) -> None: ...

    def record_reply(self, model: str, reply: Generation) -> None: ...


class Tracer:
    """Starts one trace per request. This version does nothing."""

    def start(
        self, kind: Kind, name: str, user_id: int, question: str, session: str | None = None
    ) -> AbstractContextManager[Span]:
        return Span().child(kind, name)

    def score(self, trace_id: str | None, name: str, value: float) -> None: ...

    def shutdown(self) -> None: ...


class LangfuseSpan(Span):
    def __init__(self, observation: Any) -> None:
        self._observation = observation
        self.trace_id = observation.trace_id

    @contextmanager
    def child(self, kind: Kind, name: str, data: Any = None) -> Iterator[Span]:
        observation = self._observation.start_observation(
            name=name, as_type=kind, input=shorten(data)
        )
        with _ending(observation) as span:
            yield span

    def record(self, output: Any = None, error: str | None = None) -> None:
        self._observation.update(
            output=shorten(output), level="ERROR" if error else None, status_message=error
        )

    def record_reply(self, model: str, reply: Generation) -> None:
        self._observation.update(
            model=model,
            usage_details={"input": reply.prompt_tokens, "output": reply.completion_tokens},
            cost_details=cost(reply.prompt_tokens, reply.completion_tokens),
        )


class LangfuseTracer(Tracer):
    def __init__(self, client: Any = None) -> None:
        # Imported here because it is slow to load, and most local runs don't use it.
        import langfuse
        from langfuse.span_filter import is_langfuse_span
        from opentelemetry.sdk.trace import TracerProvider

        self._propagate = langfuse.propagate_attributes
        self._client = client or langfuse.Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key.get_secret_value()
            if settings.langfuse_secret_key
            else None,
            base_url=settings.langfuse_base_url,
            # Send only spans made in this file, never ones other libraries create.
            tracer_provider=TracerProvider(),
            should_export_span=is_langfuse_span,
        )

    @contextmanager
    def start(
        self, kind: Kind, name: str, user_id: int, question: str, session: str | None = None
    ) -> Iterator[Span]:
        # A number, not an email: enough to group traces without naming anyone.
        with self._propagate(user_id=str(user_id), session_id=session):
            observation = self._client.start_observation(
                name=name, as_type=kind, input=shorten(question)
            )
            with _ending(observation) as span:
                yield span

    def score(self, trace_id: str | None, name: str, value: float) -> None:
        if trace_id:
            self._client.create_score(trace_id=trace_id, name=name, value=value)

    def shutdown(self) -> None:
        self._client.shutdown()  # sends whatever is still waiting


@contextmanager
def _ending(observation: Any) -> Iterator[LangfuseSpan]:
    """Always end the observation, and mark it if the work inside failed."""
    span = LangfuseSpan(observation)
    try:
        yield span
    except Exception as exc:
        # The type only. Error messages can contain queries or document text.
        span.record(error=type(exc).__name__)
        raise
    finally:
        observation.end()


class TracedProvider:
    """Wraps an AI provider so every call shows up in the trace. The caller can't tell."""

    def __init__(self, provider: LLMProvider, span: Span) -> None:
        self._provider = provider
        self._span = span
        self.model = provider.model

    def embed(self, texts: list[str], for_query: bool = False) -> list[list[float]]:
        with self._span.child("embedding", "embed", {"texts": len(texts)}):
            return self._provider.embed(texts, for_query)

    def generate(
        self, prompt: str, schema: type[BaseModel] | None = None, system: str = ""
    ) -> Generation:
        name = f"generate {schema.__name__}" if schema else "generate"
        with self._span.child("generation", name) as span:
            reply = self._provider.generate(prompt, schema, system)
            span.record_reply(self.model, reply)
            return reply


def cost(prompt_tokens: int, completion_tokens: int) -> dict[str, float]:
    """US dollars at the paid price, even on the free tier, so runs can be compared."""
    return {
        "input": prompt_tokens * settings.input_price_per_million / 1_000_000,
        "output": completion_tokens * settings.output_price_per_million / 1_000_000,
    }


def shorten(data: Any) -> Any:
    """Cut every text to MAX_TEXT, also inside dicts and lists."""
    if isinstance(data, str):
        return data if len(data) <= MAX_TEXT else data[:MAX_TEXT] + "..."
    if isinstance(data, dict):
        return {key: shorten(value) for key, value in data.items()}
    if isinstance(data, list):
        return [shorten(value) for value in data]
    return data


@lru_cache
def get_tracer() -> Tracer:
    if settings.langfuse_public_key and settings.langfuse_secret_key:
        return LangfuseTracer()
    logger.info("Tracing is off: no Langfuse keys are set")
    return Tracer()
