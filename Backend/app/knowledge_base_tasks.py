"""In-memory progress tracking for knowledge base ingestion tasks."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any
from uuid import uuid4


INGEST_STAGE_PERCENT: dict[str, int] = {
    "queued": 3,
    "upload_received": 8,
    "validating": 12,
    "parsing": 24,
    "chunking": 42,
    "embedding": 68,
    "indexing": 88,
    "done": 100,
    "error": 100,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class KnowledgeBaseIngestTask:
    id: str
    knowledge_base_id: str
    file_count: int
    file_names: list[str]
    stage: str = "queued"
    percent: int = INGEST_STAGE_PERCENT["queued"]
    message: str = "任务已创建，等待后端处理。"
    status: str = "running"
    detail: str | None = None
    result: dict[str, Any] | None = None
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "knowledge_base_id": self.knowledge_base_id,
            "file_count": self.file_count,
            "file_names": list(self.file_names),
            "stage": self.stage,
            "percent": self.percent,
            "message": self.message,
            "status": self.status,
            "detail": self.detail,
            "result": deepcopy(self.result),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class KnowledgeBaseIngestTaskStore:
    """Small process-local task registry used by the upload progress API."""

    def __init__(self) -> None:
        self._tasks: dict[str, KnowledgeBaseIngestTask] = {}
        self._lock = Lock()

    def create_task(
        self,
        *,
        knowledge_base_id: str,
        file_names: list[str],
    ) -> dict[str, Any]:
        task = KnowledgeBaseIngestTask(
            id=uuid4().hex,
            knowledge_base_id=knowledge_base_id,
            file_count=len(file_names),
            file_names=file_names,
        )
        with self._lock:
            self._tasks[task.id] = task
            return task.to_dict()

    def update(
        self,
        task_id: str,
        *,
        stage: str | None = None,
        percent: int | None = None,
        message: str | None = None,
        status: str | None = None,
        detail: str | None = None,
        result: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return None

            if stage is not None:
                task.stage = stage
                task.percent = INGEST_STAGE_PERCENT.get(stage, task.percent)
            if percent is not None:
                task.percent = max(0, min(100, int(percent)))
            if message is not None:
                task.message = message
            if status is not None:
                task.status = status
            if detail is not None:
                task.detail = detail
            if result is not None:
                task.result = result
            task.updated_at = _now_iso()
            return task.to_dict()

    def get(self, task_id: str) -> dict[str, Any] | None:
        with self._lock:
            task = self._tasks.get(task_id)
            return task.to_dict() if task else None


ingest_task_store = KnowledgeBaseIngestTaskStore()
