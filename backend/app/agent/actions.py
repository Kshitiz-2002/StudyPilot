from typing import Literal

from pydantic import BaseModel, Field


class AgentAction(BaseModel):
    """What the model may do on each turn: use one tool, or give the final answer."""

    action: Literal["use_tool", "answer"]
    tool_name: str = Field("", description="Only for use_tool")
    # Text that contains JSON, not a nested object, because every tool has different fields and
    # providers handle such "any shape" objects badly. The tool's own model checks it later.
    tool_input: str = Field("", description="Only for use_tool: the tool's input as JSON text")
    answer: str = Field("", description="Only for answer: the reply to the student")
