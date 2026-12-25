"""Check that an answer only cites pages the model was really shown."""

import re

from app.services.search import SearchHit

_LABEL = re.compile(r" ?\[[^\[\]]+, p\. \d+\]")


def check_citations(answer: str, hits: list[SearchHit]) -> tuple[str, list[SearchHit]]:
    """Return the answer without invented citations, and the chunks it really cites."""
    known = {hit.label for hit in hits}
    clean = _LABEL.sub(lambda m: m.group() if m.group().strip() in known else "", answer)
    return clean, [hit for hit in hits if hit.label in clean]
