3 runs of 50 questions. Each cell is the average, with the lowest and highest run in brackets.

| Metric | Baseline | Agent |
|---|---|---|
| Correct, one page | 29.7 of 30 (29.0 to 30.0) | 30.0 of 30 (30.0 to 30.0) |
| Correct, several pages | 11.0 of 12 (11.0 to 11.0) | 11.0 of 12 (11.0 to 11.0) |
| Correct, all answerable | 40.7 of 42 (40.0 to 41.0) | 41.0 of 42 (41.0 to 41.0) |
| Cites an expected page | 41.0 of 42 (41.0 to 41.0) | 41.3 of 42 (41.0 to 42.0) |
| Wrong refusals (lower is better) | 1.0 of 42 (1.0 to 1.0) | 0.7 of 42 (0.0 to 1.0) |
| Right refusals | 8.0 of 8 (8.0 to 8.0) | 8.0 of 8 (8.0 to 8.0) |
| Answers sent back for a retry | 0.0 of 50 (0.0 to 0.0) | 0.0 of 50 (0.0 to 0.0) |
| Cost per question, US dollars | 0.00033 (0.00033 to 0.00033) | 0.00143 (0.00142 to 0.00144) |
| Latency p50, ms | 998 (806 to 1113) | 2674 (1659 to 3366) |
| Latency p95, ms | 3884 (2880 to 4878) | 9566 (7616 to 12783) |

Questions whose verdict changed between runs:

- q01, baseline: wrong (The answer identifies the delay but fails to mention that it is hard to determine which action deserves credit.); correct; correct
