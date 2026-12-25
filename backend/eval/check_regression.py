"""Fail if new results are clearly worse than the saved ones.

python -m eval.check_regression eval/results/ci.json eval/ci_baseline.json
"""

import sys
from pathlib import Path

from eval.metrics import Report

# Model output varies between runs. One question of slack avoids most false alarms, at the
# price of missing small regressions until the next full run.
SLACK = 1
MAX_COST_RISE = 1.25


def find_regressions(new: Report, saved: Report) -> list[str]:
    if new.failed_calls:
        return [f"{new.failed_calls} questions failed, so the results are incomplete"]
    if new.questions != saved.questions:
        return ["the question sets differ in size: run the eval again and save a new baseline"]

    problems = []
    for name, after in new.systems.items():
        before = saved.systems[name]
        for metric in ("correct", "cited_expected_page", "right_refusals"):
            old_count, new_count = getattr(before, metric), getattr(after, metric)
            if new_count < old_count - SLACK:
                problems.append(f"{name}: {metric} fell from {old_count} to {new_count}")
        if after.wrong_refusals > before.wrong_refusals + SLACK:
            problems.append(
                f"{name}: wrong_refusals rose from {before.wrong_refusals} "
                f"to {after.wrong_refusals}"
            )
        if after.cost_per_question > before.cost_per_question * MAX_COST_RISE:
            problems.append(
                f"{name}: cost per question rose from ${before.cost_per_question:.5f} "
                f"to ${after.cost_per_question:.5f}"
            )
    return problems


def main() -> None:
    new, saved = (Report.model_validate_json(Path(arg).read_text()) for arg in sys.argv[1:3])
    problems = find_regressions(new, saved)
    if problems:
        sys.exit("Regression found:\n- " + "\n- ".join(problems))
    print("No regression.")


if __name__ == "__main__":
    main()
