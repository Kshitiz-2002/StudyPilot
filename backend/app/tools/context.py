from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.providers.base import LLMProvider, Usage
from app.services.search import SearchHit


@dataclass
class ToolContext:
    """Everything a tool needs that the model must not control.

    `user_id` comes from a verified login or access token. Tools never read it from their input,
    so no prompt, however clever, can make them open someone else's data.
    """

    db: Session
    provider: LLMProvider
    user_id: int
    usage: Usage = field(default_factory=Usage)
    # Passages shown to the model so far. Its citations are checked against these.
    seen: dict[int, SearchHit] = field(default_factory=dict)
    # What the student typed. None when we can't know, as with MCP clients.
    student_messages: list[str] | None = None
