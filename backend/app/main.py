from fastapi import FastAPI

from app.errors import add_error_handlers
from app.routes import auth, documents, health

app = FastAPI(title="StudyPilot API", version="0.1.0")
add_error_handlers(app)

for module in (health, auth, documents):
    app.include_router(module.router, prefix="/api/v1")
