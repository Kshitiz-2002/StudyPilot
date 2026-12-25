"""Average several runs of the same questions, and list the questions that changed.

python -m eval.compare_runs v2_run1 v2_run2 v2_run3 --out v2_summary

If questions failed in a run, repeat them under the name <run>_missing. They are added here.
"""

import argparse
from collections.abc import Callable

from eval.data import FOLDER
from eval.metrics import Row, Summary, summarise
from eval.run_eval import SYSTEMS, verdict

RESULTS = FOLDER / "results"


def load_run(name: str) -> list[Row]:
    rows: list[Row] = []
    for path in (RESULTS / f"{name}_rows.jsonl", RESULTS / f"{name}_missing_rows.jsonl"):
        if path.exists():
            lines = path.read_text(encoding="utf-8").splitlines()
            rows += [Row.model_validate_json(line) for line in lines]
    return rows


def outcome(row: Row) -> bool:
    """Did the system do the right thing?"""
    return row.refused if row.kind == "none" else bool(row.correct)


def retries(rows: list[Row]) -> int:
    return sum(len(row.model_answers) > 1 for row in rows)


def compare(runs: list[list[Row]]) -> str:
    questions = {(row.question_id, row.system) for row in runs[0]}
    for run in runs:
        if len(run) != len(questions) or {(r.question_id, r.system) for r in run} != questions:
            raise SystemExit("The runs don't contain the same questions, once each.")

    lines = [
        f"{len(runs)} runs of {len(questions) // len(SYSTEMS)} questions. "
        "Each cell is the average, with the lowest and highest run in brackets.",
        "",
        "| Metric | Baseline | Agent |",
        "|---|---|---|",
    ]

    def add(name: str, value: Callable[[list[Row]], float], style: str, total: int = 0) -> None:
        cells = []
        for system in SYSTEMS:
            numbers = [value([r for r in run if r.system == system]) for run in runs]
            average = sum(numbers) / len(numbers)
            low, high = min(numbers), max(numbers)
            of = f" of {total}" if total else ""
            cells.append(f"{average:{style}}{of} ({low:{style}} to {high:{style}})")
        lines.append(f"| {name} | {cells[0]} | {cells[1]} |")

    def summary(field: str) -> Callable[[list[Row]], float]:
        return lambda rows: float(getattr(summarise(rows), field))

    def correct(kind: str) -> Callable[[list[Row]], float]:
        return lambda rows: sum(outcome(r) for r in rows if r.kind == kind)

    first: Summary = summarise([r for r in runs[0] if r.system == "baseline"])
    kinds = [r.kind for r in runs[0] if r.system == "baseline"]
    add("Correct, one page", correct("single"), ".1f", kinds.count("single"))
    add("Correct, several pages", correct("multi"), ".1f", kinds.count("multi"))
    add("Correct, all answerable", summary("correct"), ".1f", first.answerable)
    add("Cites an expected page", summary("cited_expected_page"), ".1f", first.answerable)
    add("Wrong refusals (lower is better)", summary("wrong_refusals"), ".1f", first.answerable)
    add("Right refusals", summary("right_refusals"), ".1f", first.unanswerable)
    add("Answers sent back for a retry", retries, ".1f", len(kinds))
    add("Cost per question, US dollars", summary("cost_per_question"), ".5f")
    add("Latency p50, ms", summary("p50_ms"), ".0f")
    add("Latency p95, ms", summary("p95_ms"), ".0f")

    lines += ["", "Questions whose verdict changed between runs:", ""]
    by_key = [{(r.question_id, r.system): r for r in run} for run in runs]
    changed = [k for k in sorted(questions) if len({outcome(run[k]) for run in by_key}) > 1]
    for key in changed:
        lines.append(f"- {key[0]}, {key[1]}: " + "; ".join(verdict(run[key]) for run in by_key))
    return "\n".join(lines + ([] if changed else ["None."])) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare several runs of the same questions.")
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--out", required=True, help="name of the new summary file")
    args = parser.parse_args()
    path = RESULTS / f"{args.out}.md"
    if path.exists():
        raise SystemExit(f"{path.name} exists already. Choose another --out.")
    text = compare([load_run(name) for name in args.runs])
    path.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
