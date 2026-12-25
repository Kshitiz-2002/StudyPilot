# Blocked

Work that needs a key, an account or a person. Nothing here has been faked.

| Blocked | Needs | Then |
|---|---|---|
| Final evaluation results | a human check of the 50 draft questions, and a hand check of some verdicts | set `review` to `checked` in `backend/eval/questions.jsonl`, then `python -m eval.run_eval --pause 20` |
| Regression check in CI | the key as a GitHub secret, and one accepted run | copy that run's `results/ci.json` to `backend/eval/ci_baseline.json` |
| Traces in Langfuse Cloud | complete keys: the service answers 401 to the current ones | ask a question and look for the trace |
| Public deployment | an AWS server and a domain | follow the [runbook](runbook.md) |
| Rollback, backup and restore tests | a stack whose data may be deleted | run `deploy/release.sh` with a broken image, then a backup and restore |

The free tier's rate limit is tight: the full run took about 13 minutes with `--pause 8`, and still lost three questions.
