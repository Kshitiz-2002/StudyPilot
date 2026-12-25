from fastapi import APIRouter

from app.deps import CurrentUser, Db
from app.schemas import NewToken, TokenInfo, TokenRequest
from app.services import tokens

router = APIRouter(prefix="/tokens", tags=["tokens"])


@router.post("", status_code=201)
def create(body: TokenRequest, user: CurrentUser, db: Db) -> NewToken:
    """Create a token for an MCP client. This is the only time it is shown."""
    row, token = tokens.create_token(db, user.id, body.name)
    return NewToken(id=row.id, name=row.name, token=token)


@router.get("")
def list_all(user: CurrentUser, db: Db) -> list[TokenInfo]:
    return [TokenInfo.model_validate(row) for row in tokens.list_tokens(db, user.id)]


@router.delete("/{token_id}", status_code=204)
def revoke(token_id: int, user: CurrentUser, db: Db) -> None:
    """Stop a token from working, immediately."""
    tokens.revoke_token(db, user.id, token_id)
