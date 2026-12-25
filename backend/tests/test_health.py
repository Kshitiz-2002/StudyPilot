from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.db import get_db
from app.main import app


def test_tests_never_touch_the_dev_database() -> None:
    db = next(get_db())
    assert db.scalar(text("SELECT current_database()")) == "studypilot_test"


def test_health_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_is_503_when_the_database_is_down(client: TestClient) -> None:
    # Nothing listens on port 1, so this is a genuine connection failure.
    dead_engine = create_engine("postgresql+psycopg://nobody@127.0.0.1:1/none")
    app.dependency_overrides[get_db] = lambda: Session(dead_engine)

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"


def test_errors_share_one_format(client: TestClient) -> None:
    unknown_path = client.get("/api/v1/nope")
    wrong_method = client.post("/api/v1/health")
    assert (unknown_path.status_code, wrong_method.status_code) == (404, 405)
    assert set(unknown_path.json()["error"]) == {"code", "message"}


def test_unexpected_errors_hide_the_details(client: TestClient) -> None:
    def explode() -> None:
        raise RuntimeError("secret detail")

    app.dependency_overrides[get_db] = explode
    response = client.get("/api/v1/health")
    assert response.status_code == 500
    assert "secret detail" not in response.text
