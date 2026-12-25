from fastapi import APIRouter

from app.deps import Db, Provider
from app.rate_limit import LimitedUser
from app.schemas import AskRequest, AskResponse, Citation
from app.services.ask import answer_question

router = APIRouter(tags=["ask"])


@router.post("/ask")
def ask(body: AskRequest, user: LimitedUser, db: Db, provider: Provider) -> AskResponse:
    """Answer one question with the baseline pipeline."""
    result = answer_question(db, provider, user.id, body.question, body.document_ids)
    return AskResponse(
        answer=result.answer, citations=Citation.from_hits(result.cited), refused=result.refused
    )
