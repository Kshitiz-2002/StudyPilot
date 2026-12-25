"""Ask the AI provider for JSON, and check that the reply really has the right shape."""

import logging
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.providers.base import LLMProvider, Usage

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class BadOutputError(Exception):
    """The model's reply didn't match the schema, twice."""


def generate_json(
    provider: LLMProvider, usage: Usage, prompt: str, schema: type[T], system: str
) -> T:
    """Return a checked `schema` object. Retries once, and counts the tokens of both tries."""
    for _ in range(2):
        reply = provider.generate(prompt, schema=schema, system=system)
        usage.add(reply)
        try:
            return schema.model_validate_json(reply.text)
        except ValidationError as exc:
            logger.warning("Model output did not match %s: %s", schema.__name__, exc.error_count())
            # Tell the model what was wrong, because the same prompt tends to fail the same way.
            problems = "; ".join(f"{e['loc']}: {e['msg']}" for e in exc.errors())
            prompt = f"{prompt}\n\nYour last reply was not valid: {problems[:500]}. Try again."
    raise BadOutputError(schema.__name__)
