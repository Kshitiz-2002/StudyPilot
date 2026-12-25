"""Google Gemini."""

import logging
import time
from collections.abc import Callable
from typing import Any, TypeVar

import httpx2
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from app.config import settings
from app.providers.base import Generation, ProviderError

logger = logging.getLogger(__name__)
T = TypeVar("T")

# About 25,000 tokens per request, which stays under the free tier's per-minute limit.
EMBED_BATCH = 50
RETRY_CODES = {429, 500, 503}


class GeminiProvider:
    def __init__(self, client: Any = None, sleep: Callable[[float], None] = time.sleep) -> None:
        if client is None:
            if settings.gemini_api_key is None:
                raise ProviderError("GEMINI_API_KEY is not set.")
            client = genai.Client(
                api_key=settings.gemini_api_key.get_secret_value(),
                http_options=types.HttpOptions(timeout=60_000),  # milliseconds
            )
        self.model = settings.gemini_model
        self._client = client
        self._sleep = sleep  # replaced in tests, so they don't really wait

    def embed(self, texts: list[str], for_query: bool = False) -> list[list[float]]:
        # A background upload can wait out a rate limit. A person asking a question can't.
        attempts = 3 if for_query else 6
        vectors: list[list[float]] = []
        for start in range(0, len(texts), EMBED_BATCH):
            vectors += self._embed_batch(texts[start : start + EMBED_BATCH], for_query, attempts)
        if len(vectors) != len(texts):
            raise ProviderError("The provider returned the wrong number of embeddings.")
        return vectors

    def _embed_batch(self, texts: list[str], for_query: bool, attempts: int) -> list[list[float]]:
        config = types.EmbedContentConfig(
            task_type="RETRIEVAL_QUERY" if for_query else "RETRIEVAL_DOCUMENT",
            output_dimensionality=settings.embedding_dim,
        )
        response = self._with_retry(
            lambda: self._client.models.embed_content(
                model=settings.gemini_embedding_model, contents=texts, config=config
            ),
            attempts,
        )
        return [embedding.values for embedding in response.embeddings]

    def generate(
        self, prompt: str, schema: type[BaseModel] | None = None, system: str = ""
    ) -> Generation:
        config = types.GenerateContentConfig(
            system_instruction=system or None,
            temperature=0,  # the most repeatable setting, though not perfectly repeatable
            response_mime_type="application/json" if schema else None,
            response_json_schema=schema.model_json_schema() if schema else None,
        )
        response = self._with_retry(
            lambda: self._client.models.generate_content(
                model=self.model, contents=prompt, config=config
            ),
            attempts=3,
        )
        if not response.text:
            raise ProviderError("The provider returned an empty answer.")
        usage = response.usage_metadata
        return Generation(
            text=response.text,
            prompt_tokens=usage.prompt_token_count or 0,
            # Thinking tokens are billed as output, so they count too.
            completion_tokens=(usage.candidates_token_count or 0)
            + (usage.thoughts_token_count or 0),
        )

    def _with_retry(self, call: Callable[[], T], attempts: int) -> T:
        """Try again after 2, 4, 8... seconds, but only for errors that may go away."""
        for attempt in range(1, attempts + 1):
            try:
                return call()
            except errors.APIError as exc:
                if exc.code not in RETRY_CODES or attempt == attempts:
                    raise ProviderError(f"Gemini failed with status {exc.code}.") from exc
                logger.warning("Gemini status %s, attempt %s", exc.code, attempt)
                self._sleep(2**attempt)
            except httpx2.HTTPError as exc:
                raise ProviderError("Could not reach Gemini.") from exc
        raise AssertionError("unreachable")
