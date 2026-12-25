import fastapi
from app.routes.health import router as health_router

app = fastapi.FastAPI(
    title="StudyPilot API",
    description="API for StudyPilot application",
    version="1.0.0",
)

app.include_router(health_router, prefix="/api/v1")