"""JSON logs. Every line written while handling a request carries that request's id."""

import json
import logging
import time
from contextvars import ContextVar
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

# A ContextVar is like a global, but each request sees its own value. It also reaches background
# tasks, so ingestion logs can be matched to the upload that started them.
request_id: ContextVar[str] = ContextVar("request_id", default="-")

logger = logging.getLogger(__name__)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id.get(),
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def set_up_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    # Our middleware logs each request already.
    logging.getLogger("uvicorn.access").disabled = True
    # Logs full request URLs at INFO level, which is noise here.
    logging.getLogger("httpx2").setLevel(logging.WARNING)


class RequestLogMiddleware:
    """Give each request an id, return it in a header, and log how long it took."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        new_id = uuid4().hex[:12]
        request_id.set(new_id)
        start = time.perf_counter()

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"].append((b"x-request-id", new_id.encode()))
                milliseconds = round((time.perf_counter() - start) * 1000)
                # The path only, never the query string or body: those can hold private data.
                logger.info(
                    "%s %s -> %s in %s ms",
                    scope["method"],
                    scope["path"],
                    message["status"],
                    milliseconds,
                )
            await send(message)

        await self.app(scope, receive, send_with_id)
