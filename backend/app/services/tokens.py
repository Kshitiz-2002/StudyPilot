"""Personal access tokens, which let an MCP client act for one user."""

import hashlib
import secrets

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.errors import not_found
from app.models import AccessToken


def _hash(token: str) -> str:
    # A fast hash is fine here, unlike for passwords: nobody can guess 32 random bytes.
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(db: Session, user_id: int, name: str) -> tuple[AccessToken, str]:
    """Return the saved row and the token itself, which can't be read back later."""
    # The prefix makes a leaked token easy to recognise and search for.
    token = f"studypilot_{secrets.token_urlsafe(32)}"
    row = AccessToken(user_id=user_id, name=name, token_hash=_hash(token))
    db.add(row)
    db.commit()
    return row, token


def list_tokens(db: Session, user_id: int) -> list[AccessToken]:
    return list(
        db.scalars(
            select(AccessToken)
            .where(AccessToken.user_id == user_id, AccessToken.revoked_at.is_(None))
            .order_by(AccessToken.id)
        )
    )


def revoke_token(db: Session, user_id: int, token_id: int) -> None:
    revoked = db.scalar(
        update(AccessToken)
        .where(
            AccessToken.id == token_id,
            AccessToken.user_id == user_id,
            AccessToken.revoked_at.is_(None),
        )
        .values(revoked_at=func.now())
        .returning(AccessToken.id)
    )
    if revoked is None:
        raise not_found("token", token_id)
    db.commit()


def user_for_token(db: Session, token: str) -> int | None:
    """Return the token's owner, or None if it is unknown or revoked."""
    user_id = db.scalar(
        update(AccessToken)
        .where(AccessToken.token_hash == _hash(token), AccessToken.revoked_at.is_(None))
        .values(last_used_at=func.now())
        .returning(AccessToken.user_id)
    )
    db.commit()
    return user_id
