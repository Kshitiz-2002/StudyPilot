"""One error format for the whole API: {"error": {"code": ..., "message": ...}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.providers.base import ProviderError

logger = logging.getLogger(__name__)


class AppError(Exception):
    """An expected problem that is safe to show to the user."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def not_found(thing: str, thing_id: object) -> AppError:
    """Same answer for "missing" and "someone else's", so ids reveal nothing."""
    return AppError(404, f"{thing}_not_found", f"{thing.capitalize()} {thing_id} was not found.")


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return error_response(exc.status, exc.code, exc.message)

    @app.exception_handler(ProviderError)
    def handle_provider_error(request: Request, exc: ProviderError) -> JSONResponse:
        logger.error("AI provider failed: %s", exc)
        return error_response(502, "ai_unavailable", "The AI service is unavailable. Try later.")

    @app.exception_handler(HTTPException)
    def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        # Raised by FastAPI itself, for example for an unknown path (404) or method (405).
        return error_response(exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        problems = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return error_response(422, "invalid_request", "; ".join(problems))

    @app.exception_handler(Exception)
    def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # Details go to the log only: they could reveal queries or file paths.
        logger.exception("Unhandled error", exc_info=exc)
        return error_response(500, "internal_error", "Something went wrong.")
