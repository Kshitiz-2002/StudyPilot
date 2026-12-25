from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Document
from app.providers.fake import FakeProvider
from app.services.search import Mode, keyword_search, rrf_merge, search, vector_search

AddDocument = Callable[..., Document]
PAGES = [
    "Agents explore to discover better rewards.",
    "Boil the pasta for ten minutes in salted water.",
    "Theorem 4.2 states that value iteration converges.",
]


def test_rrf_rewards_agreement() -> None:
    # Chunk 2 is never first, but both searches like it.
    merged = rrf_merge([[1, 2, 3], [4, 2, 5]])
    assert merged[0] == (2, pytest.approx(1 / 62 + 1 / 62))
    assert [chunk_id for chunk_id, _ in merged] == [2, 1, 4, 3, 5]


def test_rrf_with_one_or_no_lists() -> None:
    assert [i for i, _ in rrf_merge([[7, 8]])] == [7, 8]
    assert rrf_merge([[], []]) == []


@pytest.mark.parametrize("mode", ["vector", "keyword", "hybrid"])
def test_every_mode_finds_the_right_page(
    db: Session, add_document: AddDocument, mode: Mode
) -> None:
    document = add_document(PAGES, title="RL")
    hits = search(db, FakeProvider(), document.user_id, "why do agents explore", mode=mode)
    assert (hits[0].page, hits[0].label) == (1, "[RL, p. 1]")


def test_keyword_search_needs_only_some_words_and_uses_stems(
    db: Session, add_document: AddDocument
) -> None:
    document = add_document(PAGES)
    # "exploring" matches "explore", and the unknown word doesn't rule the page out.
    assert len(keyword_search(db, document.user_id, "exploring zebras")) == 1
    assert keyword_search(db, document.user_id, "zebras") == []


@pytest.mark.parametrize("query", ["the", "?!", "a & b | !c:*", "'"])
def test_odd_queries_do_not_crash_keyword_search(
    db: Session, add_document: AddDocument, query: str
) -> None:
    keyword_search(db, add_document(PAGES).user_id, query)


def test_search_never_crosses_users(db: Session, add_document: AddDocument) -> None:
    mine, theirs = add_document(["my private notes"]), add_document(["their private notes"])
    vector = FakeProvider().embed(["private notes"])[0]
    for found in (
        vector_search(db, mine.user_id, vector),
        keyword_search(db, mine.user_id, "private notes"),
        # Even when asking for the other user's document by id.
        vector_search(db, mine.user_id, vector, [mine.id, theirs.id]),
    ):
        assert len(found) == 1
    assert vector_search(db, mine.user_id, vector, [theirs.id]) == []


def test_search_endpoint(client: TestClient, new_user: Callable[[], dict[str, str]]) -> None:
    user = new_user()
    url = "/api/v1/search"
    assert client.post(url, headers=user, json={"query": "anything"}).json() == []
    assert client.post(url, headers=user, json={"query": ""}).status_code == 422
    assert client.post(url, headers=user, json={"query": "x", "mode": "magic"}).status_code == 422
    assert client.post(url, json={"query": "x"}).status_code == 401
