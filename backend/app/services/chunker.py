"""Split a page into overlapping chunks that are small enough to search and to cite."""

from dataclasses import dataclass

# Sizes are counted in words, because the real tokenizer belongs to the LLM provider.
# English averages about 0.75 words per token, so this is roughly 500 and 80 tokens.
WORDS_PER_TOKEN = 0.75
CHUNK_WORDS = 375
OVERLAP_WORDS = 60


@dataclass
class TextChunk:
    text: str
    token_count: int  # an estimate, see above


def chunk_page(
    text: str, chunk_words: int = CHUNK_WORDS, overlap_words: int = OVERLAP_WORDS
) -> list[TextChunk]:
    """Split one page. Working page by page means a chunk always has exactly one page number.

    Neighbouring chunks share `overlap_words` words, so a sentence cut in half at the end of
    one chunk is still whole at the start of the next.
    """
    if not 0 <= overlap_words < chunk_words:
        raise ValueError("overlap must be smaller than the chunk, or we would never move forward")

    words = text.split()
    chunks: list[TextChunk] = []
    start = 0
    while start < len(words):
        piece = words[start : start + chunk_words]
        chunks.append(TextChunk(" ".join(piece), round(len(piece) / WORDS_PER_TOKEN)))
        if start + chunk_words >= len(words):
            break  # this chunk reached the end; another would only repeat the overlap
        start += chunk_words - overlap_words
    return chunks


def join_chunks(texts: list[str], overlap_words: int = OVERLAP_WORDS) -> str:
    """Undo chunk_page: every chunk after the first starts with the overlap, so skip it."""
    words: list[str] = []
    for index, text in enumerate(texts):
        words += text.split()[overlap_words if index else 0 :]
    return " ".join(words)
