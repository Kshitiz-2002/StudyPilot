from fastapi import APIRouter

from app.deps import CurrentUser, Db, Provider
from app.schemas import SearchRequest, SearchResult
from app.services.search import search

router = APIRouter(tags=["search"])


@router.post("/search")
def search_chunks(
    body: SearchRequest, user: CurrentUser, db: Db, provider: Provider
) -> list[SearchResult]:
    hits = search(db, provider, user.id, body.query, body.k, body.mode, body.document_ids)
    return [SearchResult.model_validate(hit) for hit in hits]
