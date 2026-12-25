from types import SimpleNamespace
from typing import Any

import httpx2
import pytest
from google.genai import errors

from app.providers.base import ProviderError
from app.providers.fake import FakeProvider
from app.providers.gemini import EMBED_BATCH, GeminiProvider


class FakeGeminiClient:
    """Stands in for Google's client. Fails with the given status codes first."""

    def __init__(self, failures: list[int] | None = None, text: str | None = "hi") -> None:
        self.failures = failures or []
        self.text = text
        self.batches: list[int] = []
        self.models = self

    def _maybe_fail(self) -> None:
        if self.failures:
            raise errors.APIError(self.failures.pop(0), {"error": {"message": "no"}})

    def embed_content(self, model: str, contents: list[str], config: Any) -> Any:
        self._maybe_fail()
        self.batches.append(len(contents))
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[1.0]) for _ in contents])

    def generate_content(self, model: str, contents: str, config: Any) -> Any:
        self._maybe_fail()
        usage = SimpleNamespace(
            prompt_token_count=10, candidates_token_count=3, thoughts_token_count=4
        )
        return SimpleNamespace(text=self.text, usage_metadata=usage)


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (sum(x * x for x in a) * sum(y * y for y in b)) ** 0.5


def test_fake_embeddings_are_repeatable_and_compare_words() -> None:
    fake = FakeProvider()
    question, near, far = fake.embed(["agents learn", "how agents learn", "boil the pasta"])
    assert fake.embed(["agents learn"]) == [question]
    assert cosine(question, near) > cosine(question, far)


def test_gemini_embeds_in_batches() -> None:
    client = FakeGeminiClient()
    vectors = GeminiProvider(client).embed(["text"] * (EMBED_BATCH + 5))
    assert client.batches == [EMBED_BATCH, 5]
    assert len(vectors) == EMBED_BATCH + 5


def test_rate_limits_are_retried_with_longer_waits() -> None:
    waits: list[float] = []
    provider = GeminiProvider(FakeGeminiClient(failures=[429, 429]), sleep=waits.append)
    assert provider.generate("hello").text == "hi"
    assert waits == [2, 4]


def test_gives_up_after_the_last_attempt() -> None:
    provider = GeminiProvider(FakeGeminiClient(failures=[429] * 9), sleep=lambda _: None)
    with pytest.raises(ProviderError, match="429"):
        provider.generate("hello")


def test_a_waiting_person_gets_no_late_retries() -> None:
    times = iter([0.0, 19.0])  # the first attempt took 19 of the 20 seconds
    waits: list[float] = []
    client = FakeGeminiClient(failures=[503] * 9)
    provider = GeminiProvider(client, sleep=waits.append, clock=lambda: next(times))
    with pytest.raises(ProviderError, match="503"):
        provider.generate("hello")
    assert waits == []


def test_a_background_upload_keeps_trying() -> None:
    clock = iter(range(0, 9000, 60))  # every look at the clock is a minute later
    client = FakeGeminiClient(failures=[503] * 4)
    provider = GeminiProvider(client, sleep=lambda _: None, clock=lambda: next(clock))
    assert len(provider.embed(["text"])) == 1


def test_a_bad_key_is_not_retried() -> None:
    waits: list[float] = []
    provider = GeminiProvider(FakeGeminiClient(failures=[400]), sleep=waits.append)
    with pytest.raises(ProviderError, match="400"):
        provider.generate("hello")
    assert waits == []


def test_thinking_tokens_are_counted_as_output() -> None:
    assert GeminiProvider(FakeGeminiClient()).generate("hello").completion_tokens == 7


def test_empty_answer_is_an_error() -> None:
    with pytest.raises(ProviderError, match="empty"):
        GeminiProvider(FakeGeminiClient(text=None)).generate("hello")


def test_network_failure_is_a_provider_error() -> None:
    client = FakeGeminiClient()
    client.generate_content = lambda **_: raise_(httpx2.ConnectError("offline"))  # type: ignore
    with pytest.raises(ProviderError, match="Could not reach"):
        GeminiProvider(client).generate("hello")


def raise_(exc: Exception) -> None:
    raise exc
