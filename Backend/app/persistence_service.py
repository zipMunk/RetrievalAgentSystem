"""Local persistence service for sessions, conversations, and messages."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import Settings
from app.persistence_store import ConversationStore, MessageStore, SessionStore


class PersistenceService:
    """Service orchestrating the three local file-backed stores.

    Session store   → data/sessions.json
    Conversation store → data/conversations.json
    Message store      → data/messages/<conversation_id>.json
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._session_store = SessionStore(Path(settings.session_registry_path))
        self._conversation_store = ConversationStore(Path(settings.conversation_registry_path))
        self._message_store = MessageStore(Path(settings.message_storage_dir))

    # ==================================================================
    # Sessions
    # ==================================================================

    def list_sessions(self) -> list[dict[str, Any]]:
        return self._session_store.list_all()

    def get_or_create_session(self, session_id: str | None) -> dict[str, Any]:
        return self._session_store.ensure(session_id)

    def update_session(self, session_id: str, *, title: str | None = None) -> dict[str, Any] | None:
        return self._session_store.update(session_id, title=title)

    def delete_session(self, session_id: str) -> dict[str, Any] | None:
        session = self._session_store.delete(session_id)
        if not session:
            return None

        # Cascade: delete all conversations that belong to this session
        conversations = self._conversation_store.list_by_session(session_id)
        for conv in conversations:
            self._message_store.delete_by_conversation(str(conv["id"]))
            self._conversation_store.delete(str(conv["id"]))

        return session

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        return self._session_store.get(session_id)

    # ==================================================================
    # Conversations
    # ==================================================================

    def list_conversations(self, session_id: str) -> list[dict[str, Any]]:
        return self._conversation_store.list_by_session(session_id)

    def list_all_conversations(self) -> list[dict[str, Any]]:
        return self._conversation_store.list_all()

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        return self._conversation_store.get(conversation_id)

    def create_conversation(
        self,
        *,
        session_id: str,
        title: str = "",
        dify_conversation_id: str | None = None,
    ) -> dict[str, Any]:
        # Ensure the owning session exists
        self._session_store.ensure(session_id)
        return self._conversation_store.create(
            session_id=session_id,
            title=title,
            dify_conversation_id=dify_conversation_id,
        )

    def update_conversation(
        self,
        conversation_id: str,
        *,
        title: str | None = None,
        status: str | None = None,
        dify_conversation_id: str | None = None,
    ) -> dict[str, Any] | None:
        return self._conversation_store.update(
            conversation_id,
            title=title,
            status=status,
            dify_conversation_id=dify_conversation_id,
        )

    def delete_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        conv = self._conversation_store.delete(conversation_id)
        if conv:
            self._message_store.delete_by_conversation(conversation_id)
        return conv

    # ==================================================================
    # Messages
    # ==================================================================

    def list_messages(
        self,
        conversation_id: str,
        offset: int = 0,
        limit: int = 50,
    ) -> dict[str, Any]:
        items, total = self._message_store.list_by_conversation(
            conversation_id, offset=offset, limit=limit,
        )
        return {
            "items": items,
            "total": total,
            "offset": offset,
            "limit": limit,
        }

    def add_message(
        self,
        *,
        conversation_id: str,
        role: str,
        content: str,
        dify_message_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        # Ensure the conversation exists
        conv = self._conversation_store.get(conversation_id)
        if not conv:
            raise ValueError(f"Conversation not found: {conversation_id}")

        message = self._message_store.add(
            conversation_id=conversation_id,
            role=role,
            content=content,
            dify_message_id=dify_message_id,
            metadata=metadata,
        )

        # Update stats on both conversation and session
        self._conversation_store.update_stats(conversation_id, message_increment=1)
        self._session_store.update_stats(str(conv["session_id"]), message_increment=1)

        return message

    # ==================================================================
    # Export
    # ==================================================================

    def export_conversation(self, conversation_id: str, fmt: str) -> str | dict[str, Any]:
        """Export a conversation in JSON or Markdown format."""

        conv = self._conversation_store.get(conversation_id)
        if not conv:
            raise ValueError(f"Conversation not found: {conversation_id}")

        items, _ = self._message_store.list_by_conversation(
            conversation_id, offset=0, limit=10000,
        )

        if fmt == "markdown":
            return self._format_markdown(conv, items)
        return self._format_json(conv, items)

    @staticmethod
    def _format_json(conversation: dict[str, Any], messages: list[dict[str, Any]]) -> dict[str, Any]:
        """Build a structured JSON export payload."""

        return {
            "conversation": {
                "conversation_id": conversation.get("id"),
                "session_id": conversation.get("session_id"),
                "title": conversation.get("title"),
                "status": conversation.get("status"),
                "created_at": conversation.get("created_at"),
                "updated_at": conversation.get("updated_at"),
                "message_count": conversation.get("message_count"),
                "dify_conversation_id": conversation.get("dify_conversation_id"),
            },
            "messages": [
                {
                    "message_id": msg.get("id"),
                    "role": msg.get("role"),
                    "content": msg.get("content"),
                    "created_at": msg.get("created_at"),
                    "dify_message_id": msg.get("dify_message_id"),
                    "metadata": msg.get("metadata"),
                }
                for msg in messages
            ],
            "exported_at": _now_iso(),
        }

    @staticmethod
    def _now_iso() -> str:
        from datetime import datetime, timezone
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _format_markdown(conversation: dict[str, Any], messages: list[dict[str, Any]]) -> str:
        """Render a conversation as a human-readable Markdown string."""

        lines: list[str] = []
        lines.append(f"# {conversation.get('title') or 'Conversation'}")
        lines.append("")
        lines.append(f"- **Conversation ID**: `{conversation.get('id')}`")
        lines.append(f"- **Session ID**: `{conversation.get('session_id')}`")
        lines.append(f"- **Status**: {conversation.get('status')}")
        lines.append(f"- **Messages**: {conversation.get('message_count') or len(messages)}")
        dify_id = conversation.get("dify_conversation_id")
        if dify_id:
            lines.append(f"- **Dify Conversation ID**: `{dify_id}`")
        lines.append(f"- **Created**: {conversation.get('created_at')}")
        lines.append(f"- **Updated**: {conversation.get('updated_at')}")
        lines.append("")
        lines.append("---")
        lines.append("")

        for msg in messages:
            role_emoji = {"user": "👤", "assistant": "🤖", "system": "⚙️"}.get(
                str(msg.get("role")), "❓"
            )
            role_label = str(msg.get("role") or "unknown").upper()
            lines.append(f"### {role_emoji} {role_label}")
            lines.append("")
            lines.append(str(msg.get("content") or ""))
            lines.append("")
            timestamp = msg.get("created_at") or ""
            if timestamp:
                lines.append(f"<sub>{timestamp}</sub>")
            lines.append("")
            lines.append("---")
            lines.append("")

        return "\n".join(lines)


# Re-export for convenience (used by the Markdown formatter)
_now_iso = PersistenceService._now_iso
