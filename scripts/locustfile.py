"""Load test. See scripts/README.md for how to run it.

Always point it at a server with LLM_PROVIDER=fake. It measures our own code and database, and
a real provider would only measure its rate limit, and cost money.
"""

from uuid import uuid4

from locust import HttpUser, between, task


class Student(HttpUser):
    wait_time = between(1, 3)

    def on_start(self) -> None:
        email = f"load-{uuid4().hex}@example.com"
        body = {"email": email, "password": "load-test-only"}  # pragma: allowlist secret
        token = self.client.post("/api/v1/auth/register", json=body).json()["access_token"]
        self.client.headers["Authorization"] = f"Bearer {token}"
        with open("sample.pdf", "rb") as file:
            self.client.post("/api/v1/documents", files={"file": file})

    @task(5)
    def search(self) -> None:
        self.client.post("/api/v1/search", json={"query": "exploration and rewards"})

    @task(3)
    def ask(self) -> None:
        self.client.post("/api/v1/ask", json={"question": "Why does an agent explore?"})

    @task(2)
    def documents(self) -> None:
        self.client.get("/api/v1/documents")
