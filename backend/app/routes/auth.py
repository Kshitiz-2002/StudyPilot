from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.deps import Db
from app.errors import AppError
from app.models import User
from app.schemas import LoginRequest, RegisterRequest, TokenResponse
from app.security import create_login_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(body: RegisterRequest, db: Db) -> TokenResponse:
    """Create an account and log in."""
    user = User(email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        # The unique constraint decides. Checking first would let two requests both pass.
        db.commit()
    except IntegrityError as exc:
        raise AppError(409, "email_taken", "That email is already registered.") from exc
    return TokenResponse(access_token=create_login_token(user.id))


@router.post("/login")
def login(body: LoginRequest, db: Db) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == body.email))
    password_ok = verify_password(body.password, user.password_hash if user else None)
    if user is None or not password_ok:
        # One message for both cases, so nobody can test which emails have accounts.
        raise AppError(401, "wrong_login", "Wrong email or password.")
    return TokenResponse(access_token=create_login_token(user.id))
