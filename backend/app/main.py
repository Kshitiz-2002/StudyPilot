from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.routing import Route

from app.errors import add_error_handlers
from app.logs import RequestLogMiddleware, set_up_logging
from app.mcp_server import mcp_endpoint
from app.routes import agent, ask, auth, documents, health, progress, search, tokens
from app.services.ingest import fail_interrupted_documents
from app.tracing import get_tracer

set_up_logging()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Code before `yield` runs once at startup, code after it once at shutdown."""
    fail_interrupted_documents()
    async with mcp_endpoint.running():
        yield
    get_tracer().shutdown()


app = FastAPI(title="StudyPilot API", version="0.1.0", lifespan=lifespan)
app.add_middleware(RequestLogMiddleware)
add_error_handlers(app)

for module in (health, auth, documents, search, ask, agent, progress, tokens):
    app.include_router(module.router, prefix="/api/v1")

# Not under /api/v1, because this address speaks MCP and not our own JSON.
app.router.routes.append(Route("/mcp", endpoint=mcp_endpoint))
