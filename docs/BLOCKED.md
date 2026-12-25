# Blocked

Work that needs a key, an account or a person. Nothing here has been faked.

| Blocked | Needs | Then |
|---|---|---|
| Answers from `gemini-3.8-flash` | free quota for it, or a decision to use another model | set `GEMINI_MODEL` and both prices in `.env` |
| Full evaluation results | a chosen model, and a check of the draft questions | set `review` to `checked` in `backend/eval/questions.jsonl`, then `python -m eval.run_eval` |
| Regression check in CI | the key as a GitHub secret, and one accepted run | copy that run's `results/ci.json` to `backend/eval/ci_baseline.json` |
| Traces in Langfuse Cloud | complete keys: the service answers 401 to the current ones | ask a question and look for the trace |
| Public deployment | an AWS server and a domain | follow the [runbook](runbook.md) |
| Rollback, backup and restore tests | a stack whose data may be deleted | run `deploy/release.sh` with a broken image, then a backup and restore |

The free tier's daily limit may be too small for the full evaluation, which makes several hundred calls. Use `--pause` to slow it down.
