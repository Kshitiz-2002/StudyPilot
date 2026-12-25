# Status

As of 25 December 2026. All planned features are built, and the main flows have run against real Gemini, including the full evaluation. Its questions still need a human check. [BLOCKED](BLOCKED.md) lists what is missing.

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

All runs used `gemini-3.5-flash-lite`, now the default. `gemini-3.8-flash` answered none of my test calls: they ended in 503, 504 or 429 errors.

- One PDF was uploaded, searched and asked about. The agent compared two pages, wrote a quiz question, graded the answer and named the weak topic.
- The 50-question evaluation ran once, after two runs of 10 questions.

### Full evaluation

47 questions ran in one go. The other three hit rate limits and were run separately right after. Together:

| Metric | Target | Baseline | Agent | Agent meets it |
|---|---|---|---|---|
| Accuracy, several pages | agent 15 points above baseline | 10/12 | 12/12 | yes, by 17 points |
| Accuracy, all answerable | 0.80 and no worse than baseline | 40/42 | 42/42 | yes |
| Cites an expected page | 0.90 of answers | 40/40 | 42/42 | yes |
| Refusals | 7 of 8 | 8/8 | 8/8 | yes |
| Cost per question (47) | 5 times the baseline | $0.00033 | $0.00135 | yes, 4.1 times |
| Latency p95 (47) | baseline 5 s, agent 20 s | 5.0 s | 8.2 s | yes; the baseline misses by 10 ms |

- Both baseline misses were refusals. For q42, its top five left out page 1, which the agent found. For q32 it had both pages, and the cause is unknown: the raw reply was not saved, so the model may have refused, or our citation check may have rejected a good answer.
- The gap is two questions, so chance could explain it.
- An agent this close to perfect means that the questions are too easy to show its limits.
- Latency includes waits for Gemini's rate limits.
- One tool description was changed after an earlier run on 10 of these questions.

Results: [47 questions](../backend/eval/results/full.md), [the other three](../backend/eval/results/full_missing.md)

### Why systems refuse

The evaluation now saves each raw reply and the reason for a refusal. q32, q42 and the eight unanswerable questions were run again. The scores above did not change.

- **Unanswerable:** the model itself refused all 8, in both systems.
- **q42, baseline:** the model refused again, with page 1 missing again. Vector search ranks that page 2nd and keyword search 9th, so merging puts it 6th.
- **q32, baseline:** answered correctly this time, with the same five pages.
- **q32, agent:** its first answer was right, but cited two pages in one bracket, `[databases, p. 2, operating_systems, p. 8]`. Our check rejects that format. The agent got a second try; the baseline never does. So part of the agent's lead may come from our citation check.

Results: [rerun](../backend/eval/results/rerun_refusals.md)

### Earlier runs of 10 questions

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

- Traces arriving in Langfuse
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
