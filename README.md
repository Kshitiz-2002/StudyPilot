# StudyPilot

A study tutor for your own course PDFs. It answers questions with page references, writes quizzes, grades your answers, and remembers which topics you find hard.

An agent decides which steps a request needs. It is a plain Python loop with typed tools and hard limits, without an agent framework. A simple search-then-answer pipeline runs next to it as a baseline, so the agent's benefit can be measured.

## Results

50 questions about 24 pages of short notes, answered by `gemini-3.5-flash-lite`:

| | Baseline | Agent |
|---|---|---|
| Correct, answer on one page | 30/30 | 30/30 |
| Correct, answer spread over two pages | 10/12 | 12/12 |
| Refuses when the notes have no answer | 8/8 | 8/8 |
| Cost per question | $0.00033 | $0.00135 |
| Median response time | 0.9 s | 2.5 s |

The agent helped only on questions that need several pages, and costs about 4 times as much. The difference is two questions, so it is a hint and not proof. The questions are drafts that still need a human check, the notes are easier to search than a real textbook, and the same model wrote and judged the answers. Three questions hit a rate limit and were run separately. Details are in [STATUS](docs/STATUS.md).

## How it works

```mermaid
flowchart LR
    browser["React app"] --> web["Caddy"]
    client["Other AI assistants"] -->|MCP| web
    web --> api["FastAPI"]
    api --> agent["Agent loop"]
    api --> ask["Baseline /ask"]
    agent --> tools["Tools: search, read page,<br/>quiz, grade, weak topics"]
    api -->|"/mcp"| tools
    tools --> db[("Postgres + pgvector")]
    ask --> db
    agent --> llm["Gemini"]
    ask --> llm
    tools --> llm
```

- **Search** merges vector and keyword results by rank, all inside Postgres.
- **Citations** are checked in code. An answer that cites no page the model was shown gets one retry, then becomes a refusal.
- **Limits** end every agent run: 8 steps, 30,000 tokens, 60 seconds or 3 errors in a row.
- **PDF text is untrusted.** Tools get the user from the login and never from the model, so a malicious page can't open someone else's documents. Tests play a fully fooled model to check this.
- **Tracing** with Langfuse is optional, and sends chunk ids instead of document text.

The reasoning is in the [design](docs/design/DESIGN.md), the [requirements](docs/product/PRD.md) and the [decision record](docs/adr/0001-store-vectors-in-postgres.md).

## Run it

You need Docker. In `.env`, set a password, a `JWT_SECRET`, `PUBLIC_HOST=localhost`, and a free [Gemini key](https://aistudio.google.com/apikey). Google may use free-tier input to improve its products, so upload only material you can share.

```bash
cp .env.example .env
docker compose -f docker-compose.prod.yml up -d --build
```

Then open http://localhost.

## Develop

With Python 3.11 and Node 20.19 or newer:

```bash
docker compose up -d                 # database only
cd backend
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload        # http://localhost:8000/docs
```

```bash
cd frontend
npm install
npm run dev                          # http://localhost:5173
```

Tests use a fake AI provider, so they need the database but no key: `pytest` in `backend`, `npm test` in `frontend`.

| Task | Command, from `backend` |
|---|---|
| Compare baseline and agent | `python -m eval.run_eval` |
| Load test | see [scripts](scripts/README.md) |
| Deploy | see the [runbook](docs/runbook.md) |
