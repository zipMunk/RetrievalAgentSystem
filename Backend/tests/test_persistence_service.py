"""Tests for local session / conversation / message persistence."""

from __future__ import annotations

import json
from pathlib import Path

from app.config import Settings
from app.persistence_service import PersistenceService


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        session_registry_path=str(tmp_path / "sessions.json"),
        conversation_registry_path=str(tmp_path / "conversations.json"),
        message_storage_dir=str(tmp_path / "messages"),
    )


def test_persistence_creates_empty_session_and_conversation(tmp_path: Path) -> None:
    """An empty local session and conversation should be persisted and listable."""

    service = PersistenceService(_make_settings(tmp_path))

    session = service.get_or_create_session("browser-a")
    conversation = service.create_conversation(session_id=session["id"], title="New Chat")

    listed_sessions = service.list_sessions()
    listed_conversations = service.list_conversations(session["id"])
    messages = service.list_messages(conversation["id"], offset=0, limit=50)

    assert listed_sessions
    assert listed_sessions[0]["id"] == session["id"]
    assert listed_conversations
    assert listed_conversations[0]["id"] == conversation["id"]
    assert messages["items"] == []
    assert messages["total"] == 0


def test_persistence_persists_messages_across_service_restart(tmp_path: Path) -> None:
    """Messages should remain available after recreating the service."""

    settings = _make_settings(tmp_path)
    service = PersistenceService(settings)
    session = service.get_or_create_session("browser-b")
    conversation = service.create_conversation(session_id=session["id"], title="Persistent Chat")

    service.add_message(conversation_id=conversation["id"], role="user", content="Hello")
    service.add_message(conversation_id=conversation["id"], role="assistant", content="World")

    restarted = PersistenceService(settings)
    payload = restarted.list_messages(conversation["id"], offset=0, limit=50)

    assert payload["total"] == 2
    assert [item["role"] for item in payload["items"]] == ["user", "assistant"]
    assert [item["content"] for item in payload["items"]] == ["Hello", "World"]


def test_persistence_lists_all_conversations_across_sessions(tmp_path: Path) -> None:
    """Global history should not be hidden behind browser-session partitioning."""

    service = PersistenceService(_make_settings(tmp_path))
    session_a = service.get_or_create_session("browser-a")
    session_b = service.get_or_create_session("browser-b")
    conversation_a = service.create_conversation(session_id=session_a["id"], title="History A")
    conversation_b = service.create_conversation(session_id=session_b["id"], title="History B")

    all_conversations = service.list_all_conversations()

    assert {item["id"] for item in all_conversations} == {
        conversation_a["id"],
        conversation_b["id"],
    }


def test_persistence_export_json_and_markdown_keep_special_characters(tmp_path: Path) -> None:
    """Exports should preserve unicode, markdown, code blocks, and HTML chars."""

    service = PersistenceService(_make_settings(tmp_path))
    session = service.get_or_create_session("browser-c")
    conversation = service.create_conversation(session_id=session["id"], title="Export Review")

    content = "emoji 😀\nmarkdown **bold**\n```python\nprint('你好')\n```\n<html>&json={\"a\":1}"
    service.add_message(conversation_id=conversation["id"], role="user", content=content)
    service.add_message(conversation_id=conversation["id"], role="assistant", content="收到：😀 你好")

    exported_json = service.export_conversation(conversation["id"], "json")
    exported_markdown = service.export_conversation(conversation["id"], "markdown")

    assert isinstance(exported_json, dict)
    assert exported_json["messages"][0]["content"] == content
    assert "😀" in exported_markdown
    assert "```python" in exported_markdown
    assert "<html>&json={\"a\":1}" in exported_markdown


def test_persistence_delete_conversation_cascades_messages(tmp_path: Path) -> None:
    """Deleting a conversation should remove its message file."""

    settings = _make_settings(tmp_path)
    service = PersistenceService(settings)
    session = service.get_or_create_session("browser-d")
    conversation = service.create_conversation(session_id=session["id"], title="Delete Me")
    service.add_message(conversation_id=conversation["id"], role="user", content="bye")

    message_file = Path(settings.message_storage_dir) / f"{conversation['id']}.json"
    assert message_file.exists()

    removed = service.delete_conversation(conversation["id"])

    assert removed is not None
    assert not message_file.exists()
    assert service.get_conversation(conversation["id"]) is None


def test_persistence_delete_session_cascades_conversations_and_messages(tmp_path: Path) -> None:
    """Deleting a session should remove all nested conversations and messages."""

    settings = _make_settings(tmp_path)
    service = PersistenceService(settings)
    session = service.get_or_create_session("browser-e")
    conversation = service.create_conversation(session_id=session["id"], title="Nested")
    service.add_message(conversation_id=conversation["id"], role="user", content="nested")

    removed = service.delete_session(session["id"])

    assert removed is not None
    assert service.get_session(session["id"]) is None
    assert service.get_conversation(conversation["id"]) is None
    assert service.list_conversations(session["id"]) == []


def test_persistence_export_json_is_reimportable_shape(tmp_path: Path) -> None:
    """JSON export should be serializable and contain stable top-level keys."""

    service = PersistenceService(_make_settings(tmp_path))
    session = service.get_or_create_session("browser-f")
    conversation = service.create_conversation(session_id=session["id"], title="Serializable")
    service.add_message(conversation_id=conversation["id"], role="user", content="payload")

    exported = service.export_conversation(conversation["id"], "json")
    encoded = json.dumps(exported, ensure_ascii=False)
    decoded = json.loads(encoded)

    assert set(decoded.keys()) == {"conversation", "messages", "exported_at"}
    assert decoded["conversation"]["conversation_id"] == conversation["id"]
    assert decoded["messages"][0]["content"] == "payload"
