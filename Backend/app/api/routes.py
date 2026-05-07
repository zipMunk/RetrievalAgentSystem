"""HTTP routes for health and retrieval."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.config import Settings, get_settings
from app.schemas import RetrievalRecord, RetrievalRequest, RetrievalResponse
from app.retrieval.service import RetrievalService

router = APIRouter()


def get_retrieval_service(settings: Settings = Depends(get_settings)) -> RetrievalService:
    """Dependency provider for retrieval service."""

    return RetrievalService(settings=settings)


@router.get("/health", tags=["System"])
async def health(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    """Service health endpoint."""

    return {
        "status": "healthy",
        "service": settings.app_name,
        "env": settings.app_env,
    }


@router.post("/api/retrieval", response_model=RetrievalResponse, tags=["Retrieval"])
async def retrieval(
    request: RetrievalRequest,
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
    service: RetrievalService = Depends(get_retrieval_service),
) -> RetrievalResponse:
    """Dify External Knowledge compatible retrieval endpoint."""

    if settings.dify_external_api_key:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing bearer token.",
            )
        token = authorization.replace("Bearer ", "", 1).strip()
        if token != settings.dify_external_api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token.",
            )

    records = service.retrieve(request)
    response_records = [RetrievalRecord(**item) for item in records]
    return RetrievalResponse(records=response_records)
