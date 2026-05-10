"""File-backed JSON stores for local session, conversation, and message persistence."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ============================================================================
# Session store
# ============================================================================


class SessionStore:
    """File-backed store for local session records.

    Sessions are the top-level registry unit.  Each session points to zero or
    more conversations.  The store is persisted as a JSON array on disk.
    """

    def __init__(self, registry_path: str | Path) -> None:
        self._registry_path = Path(registry_path)
        self._registry_path.parent.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Internal helpers (mirror KnowledgeBaseStore)
    # ------------------------------------------------------------------

    def _read_all(self) -> list[dict[str, Any]]:
        if not self._registry_path.exists():
            return []

        raw = self._registry_path.read_text(encoding="utf-8").strip()
        if not raw:
            return []

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return []

        if not isinstance(payload, list):
            return []
        return [item for item in payload if isinstance(item, dict)]

    def _write_all(self, items: list[dict[str, Any]]) -> None:
        self._registry_path.write_text(
            json.dumps(items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def list_all(self) -> list[dict[str, Any]]:
        """Return all sessions ordered by updated_at desc."""

        items = self._read_all()
        return sorted(
            items, key=lambda item: str(item.get("updated_at") or ""), reverse=True
        )

    def get(self, session_id: str) -> dict[str, Any] | None:
        """Return a single session by id."""

        for item in self._read_all():
            if item.get("id") == session_id:
                return item
        return None

    def create(self, *, title: str = "", session_id: str | None = None, client_session_id: str | None = None) -> dict[str, Any]:
        """Create a new session record and persist it."""

        items = self._read_all()
        now = _now_iso()
        record: dict[str, Any] = {
            "id": session_id or uuid4().hex,
            "client_session_id": client_session_id or session_id,
            "title": title.strip() or "New Session",
            "created_at": now,
            "updated_at": now,
            "message_count": 0,
        }
        items.append(record)
        self._write_all(items)
        return record

    def ensure(self, session_id: str | None) -> dict[str, Any]:
        """Get an existing session by id or create a new one.

        This is the primary lookup-or-init entry point for callers that just
        need a valid session record.
        """

        if session_id:
            existing = self.get(session_id)
            if existing:
                return existing
            return self.create(title="Browser Session", session_id=session_id, client_session_id=session_id)
        return self.create()

    def update_stats(self, session_id: str, *, message_increment: int) -> dict[str, Any] | None:
        """Atomically update the message_count and updated_at timestamp."""

        items = self._read_all()
        updated: dict[str, Any] | None = None
        for item in items:
            if item.get("id") != session_id:
                continue
            current_count = int(item.get("message_count") or 0)
            item["message_count"] = max(current_count + message_increment, 0)
            item["updated_at"] = _now_iso()
            updated = item
            break

        if updated:
            self._write_all(items)
        return updated

    def delete(self, session_id: str) -> dict[str, Any] | None:
        """Delete a session and return the removed record."""

        items = self._read_all()
        removed: dict[str, Any] | None = None
        kept: list[dict[str, Any]] = []
        for item in items:
            if item.get("id") == session_id:
                removed = item
                continue
            kept.append(item)

        if removed:
            self._write_all(kept)
        return removed

    def update(self, session_id: str, *, title: str | None = None) -> dict[str, Any] | None:
        """Update mutable session fields and touch updated_at."""

        items = self._read_all()
        updated: dict[str, Any] | None = None
        for item in items:
            if item.get("id") != session_id:
                continue
            if title is not None:
                item["title"] = title.strip() or item.get("title") or "Session"
            item["updated_at"] = _now_iso()
            updated = item
            break

        if updated:
            self._write_all(items)
        return updated


# ============================================================================
# Conversation store
# ============================================================================


class ConversationStore:
    """File-backed store for local conversation records.

    Each conversation belongs to exactly one session and can optionally
    reference a Dify conversation id for continuity across the remote service.
    """

    def __init__(self, registry_path: str | Path) -> None:
        self._registry_path = Path(registry_path)
        self._registry_path.parent.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _read_all(self) -> list[dict[str, Any]]:
        if not self._registry_path.exists():
            return []

        raw = self._registry_path.read_text(encoding="utf-8").strip()
        if not raw:
            return []

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return []

        if not isinstance(payload, list):
            return []
        return [item for item in payload if isinstance(item, dict)]

    def _write_all(self, items: list[dict[str, Any]]) -> None:
        self._registry_path.write_text(
            json.dumps(items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def list_by_session(self, session_id: str) -> list[dict[str, Any]]:
        """Return all conversations for a session, newest first."""

        items = self._read_all()
        filtered = [item for item in items if item.get("session_id") == session_id]
        return sorted(
            filtered, key=lambda item: str(item.get("updated_at") or ""), reverse=True
        )

    def list_all(self) -> list[dict[str, Any]]:
        """Return all conversations across local sessions, newest first."""

        items = self._read_all()
        return sorted(
            items, key=lambda item: str(item.get("updated_at") or ""), reverse=True
        )

    def get(self, conversation_id: str) -> dict[str, Any] | None:
        """Return a single conversation by id."""

        for item in self._read_all():
            if item.get("id") == conversation_id:
                return item
        return None

    def create(
        self,
        *,
        session_id: str,
        title: str = "",
        dify_conversation_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a new conversation record."""

        items = self._read_all()
        now = _now_iso()
        record: dict[str, Any] = {
            "id": uuid4().hex,
            "session_id": session_id,
            "title": title.strip() or "New Conversation",
            "created_at": now,
            "updated_at": now,
            "message_count": 0,
            "dify_conversation_id": dify_conversation_id,
            "status": "active",
        }
        items.append(record)
        self._write_all(items)
        return record

    def update(
        self,
        conversation_id: str,
        *,
        title: str | None = None,
        status: str | None = None,
        dify_conversation_id: str | None = None,
    ) -> dict[str, Any] | None:
        """Update mutable fields of a conversation record."""

        items = self._read_all()
        updated: dict[str, Any] | None = None
        for item in items:
            if item.get("id") != conversation_id:
                continue
            if title is not None:
                item["title"] = title.strip()
            if status is not None:
                item["status"] = status
            if dify_conversation_id is not None:
                item["dify_conversation_id"] = dify_conversation_id
            item["updated_at"] = _now_iso()
            updated = item
            break

        if updated:
            self._write_all(items)
        return updated

    def update_stats(self, conversation_id: str, *, message_increment: int) -> dict[str, Any] | None:
        """Atomically update message_count and updated_at."""

        items = self._read_all()
        updated: dict[str, Any] | None = None
        for item in items:
            if item.get("id") != conversation_id:
                continue
            current_count = int(item.get("message_count") or 0)
            item["message_count"] = max(current_count + message_increment, 0)
            item["updated_at"] = _now_iso()
            updated = item
            break

        if updated:
            self._write_all(items)
        return updated

    def delete(self, conversation_id: str) -> dict[str, Any] | None:
        """Delete a conversation record and return it."""

        items = self._read_all()
        removed: dict[str, Any] | None = None
        kept: list[dict[str, Any]] = []
        for item in items:
            if item.get("id") == conversation_id:
                removed = item
                continue
            kept.append(item)

        if removed:
            self._write_all(kept)
        return removed


# ============================================================================
# Message store
# ============================================================================


class MessageStore:
    """File-backed store for local message persistence.

    Messages are stored one file per conversation to keep individual files
    small and avoid full-registry scans on every message operation.
    """

    def __init__(self, base_dir: str | Path) -> None:
        self._base_dir = Path(base_dir)
        self._base_dir.mkdir(parents=True, exist_ok=True)

    def _file_path(self, conversation_id: str) -> Path:
        return self._base_dir / f"{conversation_id}.json"

    def _read_all(self, conversation_id: str) -> list[dict[str, Any]]:
        path = self._file_path(conversation_id)
        if not path.exists():
            return []

        raw = path.read_text(encoding="utf-8").strip()
        if not raw:
            return []

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return []

        if not isinstance(payload, list):
            return []
        return [item for item in payload if isinstance(item, dict)]

    def _write_all(self, conversation_id: str, items: list[dict[str, Any]]) -> None:
        path = self._file_path(conversation_id)
        path.write_text(
            json.dumps(items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def list_by_conversation(
        self,
        conversation_id: str,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[dict[str, Any]], int]:
        """Return paginated messages for a conversation (oldest first)."""

        items = self._read_all(conversation_id)
        items.sort(key=lambda item: str(item.get("created_at") or ""))
        total = len(items)
        paged = items[offset : offset + limit]
        return paged, total

    def add(self, *, conversation_id: str, role: str, content: str, dify_message_id: str | None = None, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        """Append a single message to the conversation file."""

        items = self._read_all(conversation_id)
        now = _now_iso()
        record: dict[str, Any] = {
            "id": uuid4().hex,
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "created_at": now,
            "dify_message_id": dify_message_id,
            "metadata": dict(metadata or {}),
        }
        items.append(record)
        self._write_all(conversation_id, items)
        return record

    def delete_by_conversation(self, conversation_id: str) -> None:
        """Remove the message file for a conversation."""

        path = self._file_path(conversation_id)
        if path.exists():
            path.unlink()
