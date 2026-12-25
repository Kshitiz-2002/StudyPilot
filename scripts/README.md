# Load test

Measures the API and the database with the fake AI provider, so real answers will be slower.

From `backend/`, start the API on a separate database:

```bash
docker compose exec db sh -c 'createdb -U "$POSTGRES_USER" studypilot_load'
export POSTGRES_DB=studypilot_load LLM_PROVIDER=fake
alembic upgrade head
uvicorn app.main:app --port 8000
```

From `scripts/`, in a second terminal, put any text PDF next to `locustfile.py` as `sample.pdf`:

```bash
pip install locust==2.48.0
locust --headless --users 20 --spawn-rate 5 --run-time 45s --host http://localhost:8000
```

`/ask` is limited to 20 calls a minute per user, so a few 429 answers are normal.
