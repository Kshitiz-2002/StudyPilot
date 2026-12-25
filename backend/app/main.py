from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.errors import add_error_handlers
from app.logs import RequestLogMiddleware, set_up_logging
from app.routes import agent, ask, auth, documents, health, progress, search
from app.services.ingest import fail_interrupted_documents

set_up_logging()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Code before `yield` runs once at startup."""
    fail_interrupted_documents()
    yield


app = FastAPI(title="StudyPilot API", version="0.1.0", lifespan=lifespan)
app.add_middleware(RequestLogMiddleware)
add_error_handlers(app)

for module in (health, auth, documents, search, ask, agent, progress):
    app.include_router(module.router, prefix="/api/v1")
