"""Local private knowledge base registry storage."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def slugify_name(name: str) -> str:
    """Convert a display name into a stable slug fragment."""

    lowered = name.strip().lower()
    lowered = re.sub(r"[^a-z0-9]+", "-", lowered)
    lowered = re.sub(r"-{2,}", "-", lowered).strip("-")
    return lowered or f"kb-{uuid4().hex[:8]}"


class KnowledgeBaseStore:
    """File-backed store for private knowledge base metadata."""

    def __init__(self, registry_path: str | Path) -> None:
        self._registry_path = Path(registry_path)
        self._registry_path.parent.mkdir(parents=True, exist_ok=True)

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

    def list_all(self) -> list[dict[str, Any]]:
        """Return all knowledge bases ordered by updated time desc."""

        items = self._read_all()
        return sorted(items, key=lambda item: str(item.get("updated_at") or ""), reverse=True)

    def get(self, knowledge_base_id: str) -> dict[str, Any] | None:
        """Return a single knowledge base by id."""

        for item in self._read_all():
            if item.get("id") == knowledge_base_id:
                return item
        return None

    def get_by_slug(self, slug: str) -> dict[str, Any] | None:
        """Return a single knowledge base by slug."""

        for item in self._read_all():
            if item.get("slug") == slug:
                return item
        return None

    def create(self, *, name: str, description: str, owner: str = "local") -> dict[str, Any]:
        """Create a new knowledge base registry record."""

        items = self._read_all()
        slug = slugify_name(name)
        existing_slugs = {str(item.get("slug") or "") for item in items}
        if slug in existing_slugs:
            slug = f"{slug}-{uuid4().hex[:6]}"

        now = _now_iso()
        record = {
            "id": uuid4().hex,
            "name": name.strip(),
            "slug": slug,
            "description": description.strip(),
            "owner": owner,
            "collection_name": f"kb_{slug}",
            "document_count": 0,
            "chunk_count": 0,
            "created_at": now,
            "updated_at": now,
            "last_ingested_at": None,
            "status": "empty",
        }
        items.append(record)
        self._write_all(items)
        return record

    def update_stats(
        self,
        knowledge_base_id: str,
        *,
        document_increment: int,
        chunk_increment: int,
    ) -> dict[str, Any] | None:
        """Update ingestion statistics for a knowledge base."""

        items = self._read_all()
        updated: dict[str, Any] | None = None
        for item in items:
            if item.get("id") != knowledge_base_id:
                continue
            item["document_count"] = max(int(item.get("document_count") or 0) + document_increment, 0)
            item["chunk_count"] = max(int(item.get("chunk_count") or 0) + chunk_increment, 0)
            item["status"] = "ready" if item["chunk_count"] > 0 else "empty"
            item["last_ingested_at"] = _now_iso()
            item["updated_at"] = item["last_ingested_at"]
            updated = item
            break

        if updated:
            self._write_all(items)
        return updated

    def delete(self, knowledge_base_id: str) -> dict[str, Any] | None:
        """Delete a knowledge base metadata record."""

        items = self._read_all()
        removed: dict[str, Any] | None = None
        kept: list[dict[str, Any]] = []
        for item in items:
            if item.get("id") == knowledge_base_id:
                removed = item
                continue
            kept.append(item)

        if removed:
            self._write_all(kept)
        return removed
