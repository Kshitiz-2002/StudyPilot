"""Password hashing and login tokens."""

from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.config import settings
from app.errors import AppError

ALGORITHM = "HS256"

# Argon2 is slow and memory-hungry on purpose, which makes guessing stolen hashes expensive.
_hasher = PasswordHash.recommended()

# Checked when an email is unknown, so both kinds of failed login take the same time.
_DUMMY_HASH = _hasher.hash("no user has this password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    matches = _hasher.verify(password, password_hash or _DUMMY_HASH)
    return matches and password_hash is not None


def create_login_token(user_id: int) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=settings.jwt_minutes)
    payload = {"sub": str(user_id), "exp": expires}
    return jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def read_login_token(token: str) -> int:
    """Return the user id inside a token, or raise 401 if it is fake or expired."""
    try:
        # Naming the algorithm matters: otherwise a token could ask for "none" and skip the check.
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise AppError(401, "invalid_token", "Log in again.") from exc
