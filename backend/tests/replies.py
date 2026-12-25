"""Ready-made model replies for FakeProvider."""

import json
from typing import Any


def grade_reply(accuracy: int, completeness: int, clarity: int) -> str:
    rubric = {"accuracy": accuracy, "completeness": completeness, "clarity": clarity}
    return json.dumps({"rubric": rubric, "feedback": "You missed 'better rewards'."})


def quiz_reply(*items: tuple[int, str, str]) -> str:
    """Each item is (source number, topic, question)."""
    questions: list[dict[str, Any]] = [
        {"source_number": number, "topic": topic, "question": question, "reference_answer": "REF"}
        for number, topic, question in items
    ]
    return json.dumps({"questions": questions})


def use_tool(name: str, **arguments: Any) -> str:
    return json.dumps(
        {"action": "use_tool", "tool_name": name, "tool_input": json.dumps(arguments)}
    )


def final_answer(text: str) -> str:
    return json.dumps({"action": "answer", "answer": text})
