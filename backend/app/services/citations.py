"""Check that an answer only cites pages the model was really shown."""

import re
from dataclasses import dataclass

from app.services.prompts import REFUSAL
from app.services.search import SearchHit

_BRACKET = re.compile(r" ?\[[^\[\]]+, p\. \d+\]")  # one or more pages in one pair of brackets
_PAGE = re.compile(r"(?:(.+?), )?p\. (\d+)(?:[,;] |$)")
CITATION_RETRIES = 1  # the same for the baseline and the agent


@dataclass
class ModelAnswer:
    """What the model wrote, before we changed anything, and why we didn't accept it."""

    text: str
    problem: str | None  # None if it was accepted


def can_retry(answers: list[ModelAnswer]) -> bool:
    """A rejected citation may be a slip in the format, so the model gets another try.

    The model's own refusal is final.
    """
    rejected = [a for a in answers if a.problem in ("invalid_citation", "no_citation")]
    return bool(rejected) and answers[-1] is rejected[-1] and len(rejected) <= CITATION_RETRIES


def find_problem(answer: str, hits: list[SearchHit]) -> str | None:
    """Why an answer can't be shown, or None if it cites at least one page the model was shown."""
    if REFUSAL in answer:
        return "model_refused"
    if check_citations(answer, hits)[1]:
        return None
    return "invalid_citation" if _BRACKET.search(answer) else "no_citation"


def check_citations(answer: str, hits: list[SearchHit]) -> tuple[str, list[SearchHit]]:
    """Return the answer without invented citations, and the chunks it really cites."""
    known = {hit.label for hit in hits}

    def check(bracket: re.Match[str]) -> str:
        labels = _split(bracket.group().strip(), known)
        # One wrong page makes the whole bracket untrustworthy, so it is all or nothing.
        return " " + " ".join(labels) if known.issuperset(labels) else ""

    clean = _BRACKET.sub(check, answer).strip()
    return clean, [hit for hit in hits if hit.label in clean]


def _split(bracket: str, known: set[str]) -> list[str]:
    """Turn "[A, p. 2, B, p. 8]" into "[A, p. 2]" and "[B, p. 8]"."""
    if bracket in known:
        return [bracket]
    labels, title = [], ""
    for next_title, page in _PAGE.findall(bracket[1:-1]):
        title = next_title or title  # "[A, p. 2, p. 5]" means two pages of A
        labels.append(f"[{title}, p. {page}]")
    return labels
