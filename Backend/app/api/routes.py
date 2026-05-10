"""HTTP routes for health, retrieval, and local persistence."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, status
from fastapi import UploadFile, File, Form
from fastapi.responses import PlainTextResponse

from app.config import Settings, get_settings
from app.knowledge_base_service import KnowledgeBaseService
from app.knowledge_base_tasks import ingest_task_store
from app.persistence_service import PersistenceService
from app.schemas import (
    ConversationInitRequest,
    ConversationUpdateRequest,
    MessageAddRequest,
    RetrievalRecord,
    RetrievalRequest,
    RetrievalResponse,
    SessionInitRequest,
)
from app.retrieval.service import RetrievalService

router = APIRouter()


def get_retrieval_service(settings: Settings = Depends(get_settings)) -> RetrievalService:
    """Dependency provider for retrieval service."""

    return RetrievalService(settings=settings)


def get_knowledge_base_service(settings: Settings = Depends(get_settings)) -> KnowledgeBaseService:
    """Dependency provider for knowledge base service."""

    return KnowledgeBaseService(settings=settings)


def get_persistence_service(settings: Settings = Depends(get_settings)) -> PersistenceService:
    """Dependency provider for local persistence service."""

    return PersistenceService(settings=settings)


def _run_knowledge_base_upload_task(
    task_id: str,
    knowledge_base_id: str,
    payload_files: list[dict[str, Any]],
    settings: Settings,
) -> None:
    """Run uploaded-file ingestion and publish real backend progress updates."""

    service = KnowledgeBaseService(settings=settings)

    def report(stage: str, message: str) -> None:
        ingest_task_store.update(
            task_id,
            stage=stage,
            status="running",
            message=message,
        )

    try:
        result = service.ingest_uploaded_files(
            knowledge_base_id,
            payload_files,
            progress=report,
        )
    except Exception as exc:
        ingest_task_store.update(
            task_id,
            stage="error",
            status="failed",
            message="文档处理失败，请查看错误详情。",
            detail=str(exc),
        )
        return

    result_payload = {
        "knowledge_base": result.knowledge_base,
        "loaded_files": result.loaded_files,
        "document_count": result.document_count,
        "chunk_count": result.chunk_count,
    }
    ingest_task_store.update(
        task_id,
        stage="done",
        status="succeeded",
        message=(
            f"入库完成：已处理 {result.loaded_files} 个文档，"
            f"生成 {result.chunk_count} 个检索切片。"
        ),
        result=result_payload,
    )


@router.get("/health", tags=["System"])
async def health(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    """Service health endpoint."""

    return {
        "status": "healthy",
        "service": settings.app_name,
        "env": settings.app_env,
    }


@router.post("/api/retrieval", response_model=RetrievalResponse, tags=["Retrieval"])
@router.post("/retrieval", response_model=RetrievalResponse, tags=["Retrieval"])
async def retrieval(
    request: RetrievalRequest,
    fastapi_request: Request,
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
    service: RetrievalService = Depends(get_retrieval_service),
) -> RetrievalResponse:
    """Dify External Knowledge compatible retrieval endpoint."""

    path = fastapi_request.url.path
    require_bearer = path == "/retrieval"

    if settings.dify_external_api_key and require_bearer:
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


@router.get("/api/knowledge-bases", tags=["Knowledge Base"])
async def list_knowledge_bases(
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> dict[str, list[dict[str, Any]]]:
    """List private knowledge bases."""

    return {"items": service.list_knowledge_bases()}


@router.post("/api/knowledge-bases", tags=["Knowledge Base"])
async def create_knowledge_base(
    name: str = Form(...),
    description: str = Form(default=""),
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> dict[str, Any]:
    """Create a private knowledge base."""

    return {"item": service.create_knowledge_base(name=name, description=description)}


@router.get("/api/knowledge-bases/{knowledge_base_id}", tags=["Knowledge Base"])
async def get_knowledge_base(
    knowledge_base_id: str,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> dict[str, Any]:
    """Get a private knowledge base."""

    item = service.get_knowledge_base(knowledge_base_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found.")
    return {"item": item}


@router.post("/api/knowledge-bases/{knowledge_base_id}/ingest", tags=["Knowledge Base"])
async def ingest_knowledge_base(
    knowledge_base_id: str,
    source_dir: str = Form(...),
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> dict[str, Any]:
    """Ingest a local directory into a private knowledge base."""

    try:
        result = service.ingest_directory(knowledge_base_id, source_dir)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return {
        "knowledge_base": result.knowledge_base,
        "loaded_files": result.loaded_files,
        "document_count": result.document_count,
        "chunk_count": result.chunk_count,
    }


@router.post("/api/knowledge-bases/{knowledge_base_id}/upload", tags=["Knowledge Base"])
async def upload_knowledge_base_files(
    knowledge_base_id: str,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    settings: Settings = Depends(get_settings),
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> dict[str, Any]:
    """Upload local files and start an async ingestion task with progress tracking."""

    if not service.get_knowledge_base(knowledge_base_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found.")

    payload_files: list[dict[str, Any]] = []
    for file in files:
        payload_files.append(
            {
                "name": file.filename or "document.txt",
                "content": await file.read(),
                "content_type": file.content_type or "application/octet-stream",
            }
        )

    task = ingest_task_store.create_task(
        knowledge_base_id=knowledge_base_id,
        file_names=[str(file_item["name"]) for file_item in payload_files],
    )
    ingest_task_store.update(
        str(task["id"]),
        stage="upload_received",
        status="running",
        message="文件已到达后端，正在准备进入入库流水线。",
    )
    background_tasks.add_task(
        _run_knowledge_base_upload_task,
        str(task["id"]),
        knowledge_base_id,
        payload_files,
        settings,
    )

    return {
        "task": ingest_task_store.get(str(task["id"])),
        "task_id": task["id"],
    }


@router.get("/api/knowledge-bases/{knowledge_base_id}/upload-tasks/{task_id}", tags=["Knowledge Base"])
async def get_knowledge_base_upload_task(
    knowledge_base_id: str,
    task_id: str,
) -> dict[str, Any]:
    """Return the latest progress for a knowledge base upload task."""

    task = ingest_task_store.get(task_id)
    if not task or task["knowledge_base_id"] != knowledge_base_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload task not found.")
    return {"task": task}


@router.delete("/api/knowledge-bases/{knowledge_base_id}", tags=["Knowledge Base"])
async def delete_knowledge_base(
    knowledge_base_id: str,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> dict[str, Any]:
    """Delete a private knowledge base and its collection."""

    item = service.delete_knowledge_base(knowledge_base_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found.")
    return {"deleted": item}


# ======================================================================
# Local Persistence: Sessions
# ======================================================================


@router.get("/api/sessions", tags=["Sessions"])
async def list_sessions(
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, list[dict[str, Any]]]:
    """List all local sessions ordered by recent activity."""

    return {"items": service.list_sessions()}


@router.post("/api/sessions", tags=["Sessions"])
async def get_or_create_session(
    body: SessionInitRequest,
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, Any]:
    """Look up a session by id or create a new one."""

    session = service.get_or_create_session(body.session_id)
    if body.title:
        updated = service.update_session(session["id"], title=body.title)
        if updated:
            session = updated
    return {"session": session}


@router.delete("/api/sessions/{session_id}", tags=["Sessions"])
async def delete_session(
    session_id: str,
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, Any]:
    """Delete a session and all its conversations / messages."""

    removed = service.delete_session(session_id)
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return {"deleted": removed}


@router.get("/api/sessions/{session_id}/conversations", tags=["Conversations"])
async def list_session_conversations(
    session_id: str,
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, list[dict[str, Any]]]:
    """List conversations belonging to a single local session."""

    service.get_or_create_session(session_id)
    return {"items": service.list_conversations(session_id)}


@router.get("/api/conversations", tags=["Conversations"])
async def list_all_conversations(
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, list[dict[str, Any]]]:
    """List all local conversations ordered by recent activity."""

    return {"items": service.list_all_conversations()}


# ======================================================================
# Local Persistence: Conversations
# ======================================================================


@router.post("/api/sessions/{session_id}/conversations", tags=["Conversations"])
async def create_conversation(
    session_id: str,
    body: ConversationInitRequest,
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, Any]:
    """Create a new conversation under a session."""

    conversation = service.create_conversation(
        session_id=session_id,
        title=body.title or "",
        dify_conversation_id=body.dify_conversation_id,
    )
    return {"conversation": conversation}


@router.get("/api/conversations/{conversation_id}", tags=["Conversations"])
async def get_conversation(
    conversation_id: str,
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, Any]:
    """Get conversation details."""

    conv = service.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return {"conversation": conv}


@router.patch("/api/conversations/{conversation_id}", tags=["Conversations"])
async def update_conversation(
    conversation_id: str,
    body: ConversationUpdateRequest,
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, Any]:
    """Update conversation title or status."""

    updated = service.update_conversation(
        conversation_id,
        title=body.title,
        status=body.status,
        dify_conversation_id=body.dify_conversation_id,
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return {"conversation": updated}


@router.delete("/api/conversations/{conversation_id}", tags=["Conversations"])
async def delete_conversation(
    conversation_id: str,
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, Any]:
    """Delete a conversation and its messages."""

    removed = service.delete_conversation(conversation_id)
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return {"deleted": removed}


# ======================================================================
# Local Persistence: Messages
# ======================================================================


@router.get("/api/conversations/{conversation_id}/messages", tags=["Messages"])
async def list_messages(
    conversation_id: str,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, Any]:
    """List messages for a conversation with pagination."""

    conv = service.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return service.list_messages(conversation_id, offset=offset, limit=limit)


@router.post("/api/conversations/{conversation_id}/messages", tags=["Messages"])
async def add_message(
    conversation_id: str,
    body: MessageAddRequest,
    service: PersistenceService = Depends(get_persistence_service),
) -> dict[str, Any]:
    """Persist a single message to a conversation."""

    try:
        message = service.add_message(
            conversation_id=conversation_id,
            role=body.role,
            content=body.content,
            dify_message_id=body.dify_message_id,
            metadata=body.metadata,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return {"message": message}


# ======================================================================
# Local Persistence: Export
# ======================================================================


@router.get("/api/conversations/{conversation_id}/export", tags=["Export"])
async def export_conversation(
    conversation_id: str,
    format: str = Query(default="json", description="Export format: json | markdown"),
    service: PersistenceService = Depends(get_persistence_service),
) -> Any:
    """Export a conversation in JSON or Markdown format."""

    try:
        result = service.export_conversation(conversation_id, fmt=format)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    if format == "markdown":
        return PlainTextResponse(content=str(result), media_type="text/markdown; charset=utf-8")
    return result
