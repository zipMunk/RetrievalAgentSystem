# -*- coding: utf-8 -*-
"""Run a real frontend-backend-Dify chain test and review exports."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import httpx


REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_ENV_FILE = REPO_ROOT / "my-app" / ".env.local"
FRONTEND_BASE_URL = "http://127.0.0.1:3000"


def get_session_cookie(client: httpx.Client) -> str | None:
    """Return the browser session cookie while tolerating duplicate cookie jars."""

    values = [
        cookie.value
        for cookie in client.cookies.jar
        if cookie.name == "session_id" and cookie.value
    ]
    return values[-1] if values else None


def load_env_file(env_file: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def parse_sse_stream(response: httpx.Response) -> dict[str, Any]:
    answer_parts: list[str] = []
    conversation_id = ""
    task_id = ""
    assistant_message_id = ""
    retriever_resources: list[dict[str, Any]] = []
    final_event: dict[str, Any] | None = None

    for line in response.iter_lines():
        if not line or not line.startswith("data: "):
            continue
        payload = json.loads(line[6:])
        event = payload.get("event")
        if event in {"message", "agent_message"}:
            answer_parts.append(str(payload.get("answer") or ""))
            conversation_id = str(payload.get("conversation_id") or conversation_id)
            task_id = str(payload.get("task_id") or task_id)
            assistant_message_id = str(payload.get("id") or assistant_message_id)
        elif event == "message_end":
            conversation_id = str(payload.get("conversation_id") or conversation_id)
            assistant_message_id = str(payload.get("id") or assistant_message_id)
            metadata = payload.get("metadata") or {}
            retriever_resources = list(metadata.get("retriever_resources") or [])
            final_event = payload

    return {
        "answer": "".join(answer_parts),
        "conversation_id": conversation_id,
        "task_id": task_id,
        "assistant_message_id": assistant_message_id,
        "retriever_resources": retriever_resources,
        "final_event": final_event,
    }


def create_local_conversation(client: httpx.Client, title: str) -> dict[str, Any]:
    response = client.post("/api/sessions", json={"title": title, "name": title})
    response.raise_for_status()
    return response.json()


def update_local_conversation(client: httpx.Client, conversation_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = client.put(f"/api/sessions/{conversation_id}", json=payload)
    response.raise_for_status()
    return response.json()


def append_local_message(client: httpx.Client, conversation_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = client.post(f"/api/sessions/{conversation_id}/messages", json=payload)
    response.raise_for_status()
    return response.json()


def export_local_conversation(client: httpx.Client, conversation_id: str, fmt: str) -> str | dict[str, Any]:
    response = client.get(f"/api/sessions/{conversation_id}/export", params={"format": fmt})
    response.raise_for_status()
    if fmt == "markdown":
        return response.text
    return response.json()


def fetch_local_conversation(client: httpx.Client, conversation_id: str) -> dict[str, Any]:
    response = client.get(f"/api/sessions/{conversation_id}")
    response.raise_for_status()
    return response.json()


def fetch_dify_conversations(api_url: str, api_key: str, user: str) -> list[dict[str, Any]]:
    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        response = client.get(
            f"{api_url}/conversations",
            headers={"Authorization": f"Bearer {api_key}"},
            params={"user": user, "limit": 100},
        )
        response.raise_for_status()
        payload = response.json()
        return list(payload.get("data") or [])


def fetch_dify_messages(api_url: str, api_key: str, user: str, conversation_id: str) -> list[dict[str, Any]]:
    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        response = client.get(
            f"{api_url}/messages",
            headers={"Authorization": f"Bearer {api_key}"},
            params={"user": user, "conversation_id": conversation_id, "limit": 100},
        )
        response.raise_for_status()
        payload = response.json()
        return list(payload.get("data") or [])


def run_conversation(client: httpx.Client, title: str, prompts: list[str]) -> dict[str, Any]:
    local_conversation = create_local_conversation(client, title)
    local_conversation_id = str(local_conversation["id"])
    remote_conversation_id: str | None = local_conversation.get("dify_conversation_id")
    turns: list[dict[str, Any]] = []

    for index, prompt in enumerate(prompts, start=1):
        print(f"[chain] {title} turn {index}/{len(prompts)}: {prompt}", flush=True)
        with client.stream(
            "POST",
            "/api/chat-messages",
            json={
                "inputs": {},
                "query": prompt,
                "conversation_id": remote_conversation_id,
                "response_mode": "streaming",
            },
        ) as response:
            response.raise_for_status()
            sse_payload = parse_sse_stream(response)

        remote_conversation_id = sse_payload["conversation_id"] or remote_conversation_id
        if index == 1 and remote_conversation_id:
            update_local_conversation(
                client,
                local_conversation_id,
                {
                    "title": prompt[:48],
                    "dify_conversation_id": remote_conversation_id,
                },
            )

        append_local_message(
            client,
            local_conversation_id,
            {
                "role": "user",
                "content": prompt,
                "metadata": {"query_index": index},
            },
        )
        append_local_message(
            client,
            local_conversation_id,
            {
                "role": "assistant",
                "content": sse_payload["answer"],
                "dify_message_id": sse_payload["assistant_message_id"],
                "metadata": {
                    "query_index": index,
                    "task_id": sse_payload["task_id"],
                    "retriever_resources": sse_payload["retriever_resources"],
                },
            },
        )

        turns.append(
            {
                "prompt": prompt,
                "answer": sse_payload["answer"],
                "assistant_message_id": sse_payload["assistant_message_id"],
                "task_id": sse_payload["task_id"],
                "retriever_resources_count": len(sse_payload["retriever_resources"]),
            }
        )
        print(
            f"[chain] completed turn {index}: "
            f"remote={bool(remote_conversation_id)} answer_chars={len(sse_payload['answer'])}",
            flush=True,
        )

    local_detail = fetch_local_conversation(client, local_conversation_id)
    exported_json = export_local_conversation(client, local_conversation_id, "json")
    exported_markdown = export_local_conversation(client, local_conversation_id, "markdown")

    return {
        "local_conversation_id": local_conversation_id,
        "remote_conversation_id": remote_conversation_id,
        "turns": turns,
        "local_detail": local_detail,
        "export_json": exported_json,
        "export_markdown": exported_markdown,
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    env = load_env_file(FRONTEND_ENV_FILE)
    app_id = env["NEXT_PUBLIC_APP_ID"]
    api_url = env["DIFY_API_URL"]
    api_key = env["DIFY_API_KEY"]

    prompts = [
        (
            "Semantic Retrieval Thread",
            [
                "semantic retrieval definition",
                "vector database meaning",
            ],
        ),
        (
            "Backend RAG Thread",
            [
                "fastapi backend role",
                "retrieval augmented generation meaning",
            ],
        ),
    ]

    with httpx.Client(base_url=FRONTEND_BASE_URL, timeout=180.0, follow_redirects=True, trust_env=False) as client:
        conversations = [run_conversation(client, title, queries) for title, queries in prompts]
        session_cookie = get_session_cookie(client)

    if not session_cookie:
        raise RuntimeError("session_id cookie was not established by the frontend session API")

    dify_user = f"user_{app_id}:{session_cookie}"
    dify_conversations = fetch_dify_conversations(api_url, api_key, dify_user)
    dify_messages_by_conversation = {
        item["remote_conversation_id"]: fetch_dify_messages(api_url, api_key, dify_user, item["remote_conversation_id"])
        for item in conversations
        if item["remote_conversation_id"]
    }

    review_dir = REPO_ROOT / "Backend" / "data" / "review_exports"
    review_dir.mkdir(parents=True, exist_ok=True)
    summary_path = review_dir / "real-chain-summary.json"

    summary = {
        "frontend_base_url": FRONTEND_BASE_URL,
        "dify_user": dify_user,
        "session_cookie": session_cookie,
        "conversation_runs": conversations,
        "dify_conversations": dify_conversations,
        "dify_messages_by_conversation": dify_messages_by_conversation,
    }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(summary_path)
    print(json.dumps({
        "frontend_base_url": FRONTEND_BASE_URL,
        "session_cookie": session_cookie,
        "conversation_count": len(conversations),
        "conversation_checks": [
            {
                "local_conversation_id": item["local_conversation_id"],
                "remote_conversation_id": item["remote_conversation_id"],
                "turns": len(item["turns"]),
                "local_messages": len((item.get("local_detail") or {}).get("messages") or []),
                "export_json_messages": len(((item.get("export_json") or {}).get("messages") or [])),
                "export_markdown_chars": len(item.get("export_markdown") or ""),
            }
            for item in conversations
        ],
        "dify_conversation_count": len(dify_conversations),
        "dify_message_conversation_count": len(dify_messages_by_conversation),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
