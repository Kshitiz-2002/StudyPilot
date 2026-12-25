Model `gemini-3.5-flash-lite`, 47 questions, 2026-12-25.

| Metric | Baseline | Agent |
|---|---|---|
| Correct answers | 38/40 | 40/40 |
| Cites an expected page | 38/40 | 40/40 |
| Wrong refusals (lower is better) | 2/40 | 0/40 |
| Right refusals | 7/7 | 7/7 |
| Cost per question | $0.00033 | $0.00135 |
| Latency p50 | 919 ms | 2513 ms |
| Latency p95 | 5010 ms | 8173 ms |

50 questions still need a human check.

**Incomplete:** 3 questions failed and are left out.
