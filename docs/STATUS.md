# Status

As of 24 December 2026. All planned features are built. Nothing has run against the real AI model yet, so answer quality is unknown. [BLOCKED](BLOCKED.md) lists what that needs.

## Test output

Backend, against a real Postgres with a fake AI provider:

```text
........................................................................ [ 49%]
........................................................................ [ 98%]
..                                                                       [100%]
146 passed in 8.16s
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

## What has been checked

| Area | How |
|---|---|
| Upload, search, `/ask`, login | in a browser and over HTTP, with real PDFs and the fake AI provider |
| Agent, quizzes, grading, memory | automated tests with scripted model replies |
| MCP | automated tests with the official client |
| Prompt injection limits | tests in which the model obeys the attacker |
| Langfuse | tests with the real client, but nothing was sent to the service |
| Evaluation | tests with scripted replies; there are no results |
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

- Anything with real Gemini or Langfuse accounts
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
