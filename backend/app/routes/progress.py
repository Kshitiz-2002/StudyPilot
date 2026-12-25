from fastapi import APIRouter

from app.deps import CurrentUser, Db
from app.schemas import TopicProgress
from app.services.memory import topic_progress

router = APIRouter(tags=["progress"])


@router.get("/progress")
def progress(user: CurrentUser, db: Db) -> list[TopicProgress]:
    """Mastery of every topic, weakest first."""
    return [TopicProgress.model_validate(row) for row in topic_progress(db, user.id)]
