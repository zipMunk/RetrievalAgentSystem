"""FastAPI application entry module."""

from fastapi import FastAPI

from app.api.routes import router
from app.config import get_settings


def create_app() -> FastAPI:
    """Create FastAPI app instance."""

    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Minimal and functional RAG retrieval backend service.",
    )
    app.include_router(router)
    return app


app = create_app()
