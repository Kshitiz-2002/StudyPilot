"""Look up, check and run tools. The agent and the MCP server both go through call_tool."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from app.errors import AppError
from app.providers.base import ProviderError
from app.services.structured import BadOutputError
from app.tools import functions, schemas
from app.tools.context import ToolContext

logger = logging.getLogger(__name__)


class ToolError(Exception):
    """The call failed. The message is safe for the model to read, and tells it what to fix."""


@dataclass
class Tool:
    description: str
    input_model: type[schemas.ToolInput]
    run: Callable[[ToolContext, Any], schemas.ToolOutput]


TOOLS: dict[str, Tool] = {
    "search_notes": Tool(
        "Search the student's documents. Returns the best matching passages.",
        schemas.SearchNotesInput,
        functions.search_notes,
    ),
    "read_page": Tool(
        "Read one full page of a document, for example the page after a search result.",
        schemas.ReadPageInput,
        functions.read_page,
    ),
    "make_quiz": Tool(
        "Write practice questions about a document. Returns the questions without answers.",
        schemas.MakeQuizInput,
        functions.make_quiz,
    ),
    "grade_answer": Tool(
        "Grade the student's answer to a quiz question from 0 to 5, with feedback.",
        schemas.GradeAnswerInput,
        functions.grade_answer,
    ),
    "get_weak_topics": Tool(
        "List the topics the student scores lowest on, from their graded answers.",
        schemas.GetWeakTopicsInput,
        functions.get_weak_topics,
    ),
}


def call_tool(name: str, arguments: dict[str, Any], context: ToolContext) -> schemas.ToolOutput:
    """Run one tool. Raises ToolError for anything the caller could fix or should know about."""
    tool = TOOLS.get(name)
    if tool is None:
        raise ToolError(f"There is no tool called {name!r}. Available: {', '.join(TOOLS)}.")
    try:
        return tool.run(context, tool.input_model.model_validate(arguments))
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        raise ToolError(f"Invalid input. {problems}") from exc
    except AppError as exc:
        raise ToolError(exc.message) from exc
    except BadOutputError as exc:
        raise ToolError("The AI model gave an unusable reply. Try again.") from exc
    except ProviderError:
        raise  # the whole AI service is down, so trying another tool won't help
    except Exception as exc:
        # A failed statement leaves the session unusable until it is rolled back.
        context.db.rollback()
        logger.exception("Tool %s crashed", name)
        raise ToolError("The tool failed unexpectedly.") from exc
