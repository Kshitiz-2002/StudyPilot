"""The limits that guarantee every run ends."""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from app.config import settings
from app.providers.base import Usage


@dataclass
class Limits:
    steps: int = settings.agent_max_steps
    tokens: int = settings.agent_max_tokens
    seconds: float = settings.agent_max_seconds
    errors_in_a_row: int = 3


@dataclass
class Budget:
    limits: Limits
    clock: Callable[[], float] = time.monotonic
    steps: int = 0
    errors_in_a_row: int = 0
    started: float = field(init=False)

    def __post_init__(self) -> None:
        self.started = self.clock()

    def used_up(self, usage: Usage) -> str | None:
        """Return the reason to stop, or None to carry on. Called before every AI call.

        A call's size is only known afterwards, so the last one can go slightly over.
        """
        if self.steps >= self.limits.steps:
            return "max_steps"
        if usage.total >= self.limits.tokens:
            return "token_budget"
        if self.clock() - self.started >= self.limits.seconds:
            return "timeout"
        if self.errors_in_a_row >= self.limits.errors_in_a_row:
            return "tool_errors"
        return None

    def count_step(self, failed: bool) -> None:
        self.steps += 1
        self.errors_in_a_row = self.errors_in_a_row + 1 if failed else 0
