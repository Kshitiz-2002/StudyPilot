"""Limit how often each user can call endpoints that cost LLM tokens."""

import time
from collections import defaultdict, deque
from threading import Lock
from typing import Annotated

from fastapi import Depends

from app.config import settings
from app.deps import CurrentUser
from app.errors import AppError
from app.models import User


class RateLimiter:
    """Sliding window: at most `limit` calls in any 60 seconds.

    The counts live in this process's memory. With two API processes each would count on its
    own, and users would get twice the limit. Sharing the counts would need something like Redis.
    """

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self._calls: defaultdict[int, deque[float]] = defaultdict(deque)
        self._lock = Lock()  # routes run in several threads

    def check(self, user_id: int) -> None:
        now = time.monotonic()
        with self._lock:
            calls = self._calls[user_id]
            while calls and calls[0] <= now - 60:
                calls.popleft()
            if len(calls) >= self.limit:
                raise AppError(429, "too_many_requests", "Too many requests. Wait a minute.")
            calls.append(now)

    def reset(self) -> None:
        self._calls.clear()


llm_limiter = RateLimiter(settings.llm_requests_per_minute)


def limited_user(user: CurrentUser) -> User:
    llm_limiter.check(user.id)
    return user


LimitedUser = Annotated[User, Depends(limited_user)]
