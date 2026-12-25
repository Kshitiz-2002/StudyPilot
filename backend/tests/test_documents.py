from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from tests.pdfs import make_pdf

from app.routes.documents import MAX_UPLOAD_BYTES, title_from

DOCUMENTS = "/api/v1/documents"
NewUser = Callable[[], dict[str, str]]


def upload(client: TestClient, headers: dict[str, str], content: bytes, name: str = "notes.pdf"):  # type: ignore[no-untyped-def]
    return client.post(DOCUMENTS, headers=headers, files={"file": (name, content)})


def test_upload_list_and_delete(client: TestClient, new_user: NewUser) -> None:
    user = new_user()
    response = upload(client, user, make_pdf(["Hello"]), "week_1.pdf")
    assert response.status_code == 202
    document_id = response.json()["id"]

    assert client.get(DOCUMENTS, headers=user).json()[0]["title"] == "week 1"
    assert client.delete(f"{DOCUMENTS}/{document_id}", headers=user).status_code == 204
    assert client.get(f"{DOCUMENTS}/{document_id}", headers=user).status_code == 404


def test_everything_needs_a_login(client: TestClient) -> None:
    assert client.get(DOCUMENTS).status_code == 401
    assert upload(client, {}, make_pdf(["Hello"])).status_code == 401
    assert client.get(DOCUMENTS, headers={"Authorization": "Bearer fake"}).status_code == 401


def test_other_users_documents_look_missing(client: TestClient, new_user: NewUser) -> None:
    owner, stranger = new_user(), new_user()
    document_id = upload(client, owner, make_pdf(["Private"])).json()["id"]

    assert client.get(DOCUMENTS, headers=stranger).json() == []
    assert client.get(f"{DOCUMENTS}/{document_id}", headers=stranger).status_code == 404
    assert client.delete(f"{DOCUMENTS}/{document_id}", headers=stranger).status_code == 404
    assert client.get(f"{DOCUMENTS}/{document_id}", headers=owner).status_code == 200


def test_bad_uploads(client: TestClient, new_user: NewUser) -> None:
    user = new_user()
    renamed = upload(client, user, b"just text", "fake.pdf")
    too_big = upload(client, user, b"%PDF-" + b"0" * MAX_UPLOAD_BYTES)
    no_file = client.post(DOCUMENTS, headers=user)
    assert (renamed.status_code, too_big.status_code, no_file.status_code) == (400, 413, 422)


@pytest.mark.parametrize(
    ("filename", "title"),
    [
        ("week_3 [final].pdf", "week 3 final"),
        ("../../etc/passwd.pdf", "passwd"),
        (".pdf", "pdf"),
        ("[].pdf", "Untitled"),
    ],
)
def test_title_from_filename(filename: str, title: str) -> None:
    assert title_from(filename).lstrip(".") == title
