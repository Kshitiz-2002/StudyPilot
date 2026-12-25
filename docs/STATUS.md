# Status

As of 25 December 2026. All planned features are built, and the main flows have run against real Gemini. The full evaluation has not. [BLOCKED](BLOCKED.md) lists what is missing.

## Test output

Backend, against a real Postgres with a fake AI provider:

```text
........................................................................ [ 49%]
........................................................................ [ 98%]
..                                                                       [100%]
148 passed in 8.16s
```

Frontend:

```text
 Test Files  1 passed (1)
      Tests  5 passed (5)
```

Types and style:

```text
Success: no issues found in 55 source files
All checks passed!
85 files already formatted
```

## Real model runs

The configured model, `gemini-3.8-flash`, answered none of my test calls: they ended in 503, 504 or 429 errors. These runs used `gemini-3.5-flash-lite` and real embeddings.

- One PDF was uploaded, searched and asked about. The agent compared two pages, wrote a quiz question, graded the answer and named the weak topic.
- The 10-question evaluation ran twice.

| Run | Baseline correct | Agent correct | Right refusals, both | Note |
|---|---|---|---|---|
| 1 | 6/7 | 6/7 | 2/2 | one question lost to a Gemini 503 |
| 2 | 8/8 | 8/8 | 2/2 | after the fix below |

- **Agent miss in run 1:** it searched only the document whose title seemed to fit, and the answer was in another one. The tool's description now says to search everything unless the student names a document.
- **Baseline miss in run 1:** it refused although search had found the right pages. It answered in run 2 without a change, so single runs vary.
- Run 2 is not independent evidence, because the fix came from one of its questions.
- Baseline p95 latency in run 2 includes a wait for a rate limit.

Results: [run 2](../backend/eval/results/ci_gemini-3.5-flash-lite.md)

## What has been checked

| Area | How |
|---|---|
| Upload, search, `/ask`, login | in a browser and over HTTP, with real PDFs and the fake AI provider |
| Agent, quizzes, grading, memory | automated tests with scripted model replies |
| MCP | automated tests with the official client |
| Prompt injection limits | tests in which the model obeys the attacker |
| Langfuse | tests with the real client. The service rejected the keys in use, and the app kept working |
| Evaluation | tests with scripted replies, and the runs above |
| Production stack | built and started locally over HTTP; pages, API and security headers checked |

## Load test

20 users for 45 seconds against the production stack on a laptop, with fake AI replies and 8 pages per user. This says nothing about real AI latency or a small server.

| Request | Count | Failures | p50 | p95 |
|---|---|---|---|---|
| Search | 199 | 0 | 50 ms | 54 ms |
| Ask | 139 | 0 | 57 ms | 72 ms |
| List documents | 91 | 0 | 5 ms | 7 ms |

About 40 ms of the first two seems to come from how the load tool sends requests. The same search sent with curl took 8 ms.

## Not checked

- Answers from `gemini-3.8-flash`, and traces arriving in Langfuse
- HTTPS certificates, the server setup script and the deploy workflow
- Rollback, backup and restore
- The CI result on GitHub after the latest pushes

## Known limits

- All 50 evaluation questions are drafts that need a human check.
- With `LLM_PROVIDER=fake` the tutor page can't finish a request, because the fake model can't choose actions. Quick answers work.
- Scanned PDFs without text are rejected.
- Restarting the API fails documents that are still being read.
- The rate limit is per process, so the API must run as one process.
- Other limits are in the [design](design/DESIGN.md#scaling-limits).
