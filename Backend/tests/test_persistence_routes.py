"""API tests for local session / conversation / export routes."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


def test_persistence_route_flow(tmp_path, monkeypatch) -> None:
    """Local persistence API should support create/list/get/update/message/export/delete."""

    monkeypatch.setenv("SESSION_REGISTRY_PATH", str(tmp_path / "sessions.json"))
    monkeypatch.setenv("CONVERSATION_REGISTRY_PATH", str(tmp_path / "conversations.json"))
    monkeypatch.setenv("MESSAGE_STORAGE_DIR", str(tmp_path / "messages"))
    get_settings.cache_clear()

    try:
        client = TestClient(app)

        session_response = client.post("/api/sessions", json={"session_id": "browser-route", "title": "Browser Session"})
        assert session_response.status_code == 200
        session_id = session_response.json()["session"]["id"]

        create_response = client.post(
            f"/api/sessions/{session_id}/conversations",
            json={"session_id": session_id, "title": "Route Test Conversation", "dify_conversation_id": "remote-123"},
        )
        assert create_response.status_code == 200
        conversation = create_response.json()["conversation"]
        conversation_id = conversation["id"]

        list_response = client.get(f"/api/sessions/{session_id}/conversations")
        assert list_response.status_code == 200
        assert list_response.json()["items"][0]["id"] == conversation_id

        global_list_response = client.get("/api/conversations")
        assert global_list_response.status_code == 200
        assert global_list_response.json()["items"][0]["id"] == conversation_id

        add_user = client.post(
            f"/api/conversations/{conversation_id}/messages",
            json={"conversation_id": conversation_id, "role": "user", "content": "Hello 😀", "metadata": {"kind": "route"}},
        )
        add_assistant = client.post(
            f"/api/conversations/{conversation_id}/messages",
            json={"conversation_id": conversation_id, "role": "assistant", "content": "Hi there", "metadata": {"kind": "route-reply"}},
        )
        assert add_user.status_code == 200
        assert add_assistant.status_code == 200

        message_list = client.get(f"/api/conversations/{conversation_id}/messages?offset=0&limit=50")
        assert message_list.status_code == 200
        payload = message_list.json()
        assert payload["total"] == 2
        assert [item["role"] for item in payload["items"]] == ["user", "assistant"]

        update_response = client.patch(
            f"/api/conversations/{conversation_id}",
            json={"title": "Renamed Route Conversation", "dify_conversation_id": "remote-456"},
        )
        assert update_response.status_code == 200
        assert update_response.json()["conversation"]["title"] == "Renamed Route Conversation"

        export_json = client.get(f"/api/conversations/{conversation_id}/export?format=json")
        export_markdown = client.get(f"/api/conversations/{conversation_id}/export?format=markdown")
        assert export_json.status_code == 200
        assert export_markdown.status_code == 200
        assert export_json.json()["conversation"]["conversation_id"] == conversation_id
        assert "# Renamed Route Conversation" in export_markdown.text

        delete_response = client.delete(f"/api/conversations/{conversation_id}")
        assert delete_response.status_code == 200
        assert client.get(f"/api/conversations/{conversation_id}/messages").status_code == 404
        assert not (Path(tmp_path / "messages") / f"{conversation_id}.json").exists()
    finally:
        get_settings.cache_clear()
