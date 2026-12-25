from uuid import uuid4

from fastapi import APIRouter

from app.agent.loop import run_agent
from app.agent.trace import get_run
from app.deps import CurrentUser, Db, Provider
from app.rate_limit import LimitedUser
from app.schemas import AgentRequest, AgentResponse, Citation, RunDetails, RunStep, TokenUsage

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("")
def send_message(
    body: AgentRequest, user: LimitedUser, db: Db, provider: Provider
) -> AgentResponse:
    """Send the tutor a message. Leave out conversation_id to start a new conversation."""
    conversation_id = body.conversation_id or uuid4()
    result = run_agent(db, provider, user.id, body.message, conversation_id)
    run = result.run
    return AgentResponse(
        run_id=run.id,
        conversation_id=run.conversation_id,
        answer=run.answer or "",
        citations=Citation.from_hits(result.cited),
        refused=run.stop_reason == "refused",
        stop_reason=run.stop_reason or "",
        usage=TokenUsage(
            steps=result.steps,
            prompt_tokens=run.prompt_tokens,
            completion_tokens=run.completion_tokens,
        ),
    )


@router.get("/runs/{run_id}")
def show_run(run_id: int, user: CurrentUser, db: Db) -> RunDetails:
    """Every step the tutor took for one message."""
    run, steps = get_run(db, user.id, run_id)
    return RunDetails(
        id=run.id,
        message=run.message,
        answer=run.answer,
        stop_reason=run.stop_reason,
        latency_ms=run.latency_ms,
        steps=[RunStep.model_validate(step) for step in steps],
    )
