"""Things routes ask for: a database session, the AI provider and the logged-in user."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import User
from app.providers import get_provider
from app.providers.base import LLMProvider
from app.security import read_login_token

Db = Annotated[Session, Depends(get_db)]
Provider = Annotated[LLMProvider, Depends(get_provider)]

# auto_error=False so that a missing header uses our error format instead of FastAPI's.
_bearer = HTTPBearer(auto_error=False)


def current_user(
    db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    """Return the user the token belongs to, or raise 401."""
    if credentials is None:
        raise AppError(401, "not_logged_in", "Log in first.")
    user = db.get(User, read_login_token(credentials.credentials))
    if user is None:  # the account was deleted after the token was issued
        raise AppError(401, "invalid_token", "Log in again.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
