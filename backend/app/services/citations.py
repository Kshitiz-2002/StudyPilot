"""Check that an answer only cites pages the model was really shown."""

import re
from dataclasses import dataclass

from app.services.prompts import REFUSAL
from app.services.search import SearchHit

_LABEL = re.compile(r" ?\[[^\[\]]+, p\. \d+\]")


@dataclass
class ModelAnswer:
    """What the model wrote, before we changed anything, and why we didn't accept it."""

    text: str
    problem: str | None  # None if it was accepted


def find_problem(answer: str, hits: list[SearchHit]) -> str | None:
    """Why an answer can't be shown, or None if it cites at least one page the model was shown."""
    if REFUSAL in answer:
        return "model_refused"
    if check_citations(answer, hits)[1]:
        return None
    return "invalid_citation" if _LABEL.search(answer) else "no_citation"


def check_citations(answer: str, hits: list[SearchHit]) -> tuple[str, list[SearchHit]]:
    """Return the answer without invented citations, and the chunks it really cites."""
    known = {hit.label for hit in hits}
    clean = _LABEL.sub(lambda m: m.group() if m.group().strip() in known else "", answer)
    return clean, [hit for hit in hits if hit.label in clean]
