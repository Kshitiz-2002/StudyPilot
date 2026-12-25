from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.errors import AppError
from app.models import User
from app.security import create_login_token, hash_password, read_login_token

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"


def test_register_then_login(client: TestClient) -> None:
    body = {"email": "Ana@Example.com", "password": "correct horse"}
    assert client.post(REGISTER, json=body).status_code == 201

    # Different capitals, same account.
    login = client.post(LOGIN, json={**body, "email": "ana@example.com"})
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


def test_duplicate_email_is_409(client: TestClient) -> None:
    body = {"email": "twice@example.com", "password": "correct horse"}
    client.post(REGISTER, json=body)
    assert client.post(REGISTER, json=body).status_code == 409


def test_wrong_password_and_unknown_email_look_the_same(client: TestClient) -> None:
    client.post(REGISTER, json={"email": "ben@example.com", "password": "correct horse"})
    wrong = client.post(LOGIN, json={"email": "ben@example.com", "password": "nope nope"})
    unknown = client.post(LOGIN, json={"email": "nobody@example.com", "password": "nope nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


@pytest.mark.parametrize(
    "body",
    [
        {"email": "not-an-email", "password": "correct horse"},
        {"email": "short@example.com", "password": "1234567"},
        {"email": "missing@example.com"},
    ],
)
def test_bad_registration_is_422(client: TestClient, body: dict[str, str]) -> None:
    assert client.post(REGISTER, json=body).status_code == 422


def test_passwords_are_never_stored_as_text() -> None:
    stored = User(password_hash=hash_password("correct horse")).password_hash
    assert "correct horse" not in stored
    assert stored.startswith("$argon2")


def test_token_round_trip() -> None:
    assert read_login_token(create_login_token(42)) == 42


def test_expired_and_forged_tokens_are_rejected() -> None:
    soon, past = datetime.now(UTC) + timedelta(hours=1), datetime.now(UTC) - timedelta(seconds=1)
    secret = settings.jwt_secret.get_secret_value()
    expired = jwt.encode({"sub": "1", "exp": past}, secret, algorithm="HS256")
    forged = jwt.encode({"sub": "1", "exp": soon}, "x" * 40, algorithm="HS256")
    unsigned = jwt.encode({"sub": "1", "exp": soon}, None, algorithm="none")
    for token in (expired, forged, unsigned, "not-a-token"):
        with pytest.raises(AppError) as error:
            read_login_token(token)
        assert error.value.status == 401
