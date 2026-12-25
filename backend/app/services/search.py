"""Find the chunks that best match a question: by meaning, by keywords, or both."""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import Select, func, select, text
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.orm import Session

from app.models import Chunk, Document
from app.providers.base import LLMProvider

Mode = Literal["vector", "keyword", "hybrid"]

CANDIDATES = 20  # how many each search contributes before merging
RRF_K = 60


@dataclass
class SearchHit:
    chunk_id: int
    document_id: int
    document_title: str
    page: int
    text: str
    score: float

    @property
    def label(self) -> str:
        """How this page is named in prompts and citations."""
        return f"[{self.document_title}, p. {self.page}]"


def search(
    db: Session,
    provider: LLMProvider,
    user_id: int,
    query: str,
    k: int = 5,
    mode: Mode = "hybrid",
    document_ids: list[int] | None = None,
) -> list[SearchHit]:
    """Return the user's k best chunks, best first."""
    rankings: list[list[int]] = []
    if mode in ("vector", "hybrid"):
        query_vector = provider.embed([query], for_query=True)[0]
        rankings.append(vector_search(db, user_id, query_vector, document_ids))
    if mode in ("keyword", "hybrid"):
        rankings.append(keyword_search(db, user_id, query, document_ids))
    return _load_hits(db, rrf_merge(rankings)[:k])


def vector_search(
    db: Session, user_id: int, query_vector: list[float], document_ids: list[int] | None = None
) -> list[int]:
    """Chunk ids by cosine distance, nearest first."""
    # HNSW finds near vectors first and filters by owner after, so a small user could be left
    # with nothing. This tells pgvector to keep scanning until enough rows pass the filter.
    db.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
    query = (
        _owned_chunks(user_id, document_ids)
        .order_by(Chunk.embedding.cosine_distance(query_vector))
        .limit(CANDIDATES)
    )
    return list(db.scalars(query))


def keyword_search(
    db: Session, user_id: int, question: str, document_ids: list[int] | None = None
) -> list[int]:
    """Chunk ids by full-text rank, best first."""
    # plainto_tsquery joins words with & (all must match), which is too strict for a whole
    # question. Swapping in | means any word can match, and ts_rank_cd puts the best first.
    all_words = func.plainto_tsquery("english", question)
    any_word = func.replace(all_words.cast(Chunk.text.type), "&", "|").cast(TSQUERY)
    query = (
        _owned_chunks(user_id, document_ids)
        .where(Chunk.tsv.bool_op("@@")(any_word))
        .order_by(func.ts_rank_cd(Chunk.tsv, any_word).desc(), Chunk.id)
        .limit(CANDIDATES)
    )
    return list(db.scalars(query))


def rrf_merge(rankings: list[list[int]], k: int = RRF_K) -> list[tuple[int, float]]:
    """Reciprocal Rank Fusion: merge ranked lists into (chunk id, score), best first.

    A chunk earns 1 / (k + rank) from every list it appears in. Only ranks are used, because
    cosine distances and keyword scores are on different scales and can't be added up.
    """
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (k + rank)
    # The id breaks ties, so the same search always gives the same order.
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def _owned_chunks(user_id: int, document_ids: list[int] | None) -> Select[int]:
    """Every search starts here, so the ownership check can't be forgotten."""
    query = select(Chunk.id).join(Document).where(Document.user_id == user_id)
    if document_ids is not None:
        query = query.where(Document.id.in_(document_ids))
    return query


def _load_hits(db: Session, ranked: list[tuple[int, float]]) -> list[SearchHit]:
    query = (
        select(Chunk.id, Chunk.document_id, Document.title, Chunk.page, Chunk.text)
        .join(Document)
        .where(Chunk.id.in_([chunk_id for chunk_id, _ in ranked]))
    )
    rows = {row.id: row for row in db.execute(query)}
    return [
        SearchHit(chunk_id, row.document_id, row.title, row.page, row.text, score)
        for chunk_id, score in ranked
        if (row := rows.get(chunk_id))
    ]
