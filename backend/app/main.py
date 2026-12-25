from fastapi import FastAPI

from app.errors import add_error_handlers
from app.routes import health

app = FastAPI(title="StudyPilot API", version="0.1.0")
add_error_handlers(app)

app.include_router(health.router, prefix="/api/v1")
