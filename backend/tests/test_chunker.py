import pytest

from app.services.chunker import chunk_page, join_chunks


def words(count: int) -> str:
    return " ".join(f"w{i}" for i in range(count))


def test_overlap_is_shared_between_neighbours() -> None:
    chunks = chunk_page(words(10), chunk_words=5, overlap_words=2)
    assert [c.text for c in chunks] == ["w0 w1 w2 w3 w4", "w3 w4 w5 w6 w7", "w6 w7 w8 w9"]


def test_short_page_is_one_chunk() -> None:
    chunks = chunk_page("just a few words")
    assert [c.text for c in chunks] == ["just a few words"]
    assert chunks[0].token_count == 5


def test_empty_page_has_no_chunks() -> None:
    assert chunk_page("   ") == []


def test_no_leftover_chunk_that_is_only_overlap() -> None:
    assert len(chunk_page(words(5), chunk_words=5, overlap_words=2)) == 1
    assert len(chunk_page(words(8), chunk_words=5, overlap_words=2)) == 2


@pytest.mark.parametrize("count", [1, 374, 375, 376, 690, 691, 2000])
def test_joining_chunks_gives_back_the_page(count: int) -> None:
    assert join_chunks([c.text for c in chunk_page(words(count))]) == words(count)


def test_overlap_as_big_as_the_chunk_is_refused() -> None:
    with pytest.raises(ValueError, match="never move forward"):
        chunk_page("a b c", chunk_words=5, overlap_words=5)
