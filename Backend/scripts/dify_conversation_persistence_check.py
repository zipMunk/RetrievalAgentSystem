#!/usr/bin/env python3
"""Direct Dify API smoke test for conversation persistence behavior.

This script validates three capabilities against a configured Dify app:
1. List historical conversations for a deterministic test user.
2. Fetch saved messages for a selected conversation.
3. Continue chatting within the same conversation using prior context.

Usage:
    uv run python Backend/scripts/dify_conversation_persistence_check.py --help
    uv run python Backend/scripts/dify_conversation_persistence_check.py --verbose
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = REPO_ROOT / "my-app" / ".env.local"


class DifyApiError(RuntimeError):
    """Raised when the remote Dify API returns a non-success response."""


@dataclass(frozen=True)
class Config:
    """Configuration required for direct Dify API access."""

    api_url: str
    api_key: str
    app_id: str


@dataclass(frozen=True)
class CheckResult:
    """Structured summary for one verification step."""

    name: str
    passed: bool
    details: str


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser."""

    parser = argparse.ArgumentParser(
        description="Smoke test Dify conversation persistence APIs with direct HTTP requests.",
    )
    parser.add_argument(
        "--env-file",
        default=str(DEFAULT_ENV_FILE),
        help="Path to the env file that contains DIFY_API_URL, DIFY_API_KEY, and NEXT_PUBLIC_APP_ID.",
    )
    parser.add_argument(
        "--user-suffix",
        default="persistence-smoke-user",
        help="Suffix appended to the Dify user id pattern user_<APP_ID>:<suffix>.",
    )
    parser.add_argument(
        "--marker",
        default="PERSIST-CHECK-001",
        help="Marker string used to test historical context continuity.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Conversation/message list limit for GET requests.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print detailed request and response summaries.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the final summary as JSON.",
    )
    return parser


def load_env_file(env_file: Path) -> dict[str, str]:
    """Load a simple KEY=VALUE env file without mutating process environment."""

    if not env_file.exists() or not env_file.is_file():
        raise FileNotFoundError(f"Env file not found: {env_file}")

    values: dict[str, str] = {}
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_config(env_file: Path) -> Config:
    """Load Dify configuration from the frontend env file."""

    values = load_env_file(env_file)
    api_url = values.get("DIFY_API_URL", "").strip().rstrip("/")
    api_key = values.get("DIFY_API_KEY", "").strip()
    app_id = values.get("NEXT_PUBLIC_APP_ID", "").strip()

    missing = [
        key
        for key, value in {
            "DIFY_API_URL": api_url,
            "DIFY_API_KEY": api_key,
            "NEXT_PUBLIC_APP_ID": app_id,
        }.items()
        if not value
    ]
    if missing:
        raise ValueError(f"Missing required config values: {', '.join(missing)}")

    return Config(api_url=api_url, api_key=api_key, app_id=app_id)


def build_test_user(app_id: str, user_suffix: str) -> str:
    """Build the deterministic test user id that matches the app's current pattern."""

    return f"user_{app_id}:{user_suffix}"


def build_json_request(
    config: Config,
    method: str,
    path: str,
    *,
    query: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
) -> tuple[str, dict[str, str], dict[str, Any] | None, dict[str, Any] | None]:
    """Build URL, headers, query, and body for the Dify API request."""

    url = f"{config.api_url}/{path.lstrip('/')}"
    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "User-Agent": "python-httpx-dify-check/1.0",
    }
    clean_query = {k: v for k, v in (query or {}).items() if v is not None}
    return url, headers, clean_query or None, body


def execute_json_request(
    method: str,
    url: str,
    headers: dict[str, str],
    *,
    query: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute the request and decode the JSON response body."""

    try:
        with httpx.Client(timeout=60.0, follow_redirects=True) as client:
            response = client.request(
                method=method.upper(),
                url=url,
                headers=headers,
                params=query,
                json=body,
            )
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        body_text = exc.response.text
        raise DifyApiError(f"HTTP {exc.response.status_code} for {url}: {body_text}") from exc
    except httpx.HTTPError as exc:
        raise DifyApiError(f"Failed to reach Dify API at {url}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise DifyApiError(f"Non-JSON response from {url}: {exc}") from exc


def post_chat_message(
    config: Config,
    *,
    user: str,
    query_text: str,
    conversation_id: str | None = None,
    verbose: bool = False,
) -> dict[str, Any]:
    """Send one blocking chat request to Dify."""

    body: dict[str, Any] = {
        "inputs": {},
        "query": query_text,
        "response_mode": "blocking",
        "user": user,
    }
    if conversation_id:
        body["conversation_id"] = conversation_id

    if verbose:
        print(f"[POST] /chat-messages body={json.dumps(body, ensure_ascii=False)}")

    url, headers, query, request_body = build_json_request(config, "POST", "/chat-messages", body=body)
    return execute_json_request("POST", url, headers, query=query, body=request_body)


def list_conversations(config: Config, *, user: str, limit: int, verbose: bool = False) -> dict[str, Any]:
    """List historical conversations for the given user."""

    query = {
        "user": user,
        "limit": limit,
    }
    if verbose:
        print(f"[GET] /conversations query={query}")
    url, headers, request_query, request_body = build_json_request(config, "GET", "/conversations", query=query)
    return execute_json_request("GET", url, headers, query=request_query, body=request_body)


def list_messages(
    config: Config,
    *,
    user: str,
    conversation_id: str,
    limit: int,
    verbose: bool = False,
) -> dict[str, Any]:
    """List message history for a specific conversation."""

    query = {
        "user": user,
        "conversation_id": conversation_id,
        "limit": limit,
    }
    if verbose:
        print(f"[GET] /messages query={query}")
    url, headers, request_query, request_body = build_json_request(config, "GET", "/messages", query=query)
    return execute_json_request("GET", url, headers, query=request_query, body=request_body)


def conversation_exists(conversations_payload: dict[str, Any], conversation_id: str) -> bool:
    """Check whether the target conversation id is present in the list payload."""

    items = conversations_payload.get("data")
    if not isinstance(items, list):
        return False
    return any(isinstance(item, dict) and item.get("id") == conversation_id for item in items)


def extract_messages(messages_payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize message list payload."""

    items = messages_payload.get("data")
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict)]


def message_history_contains_marker(messages: list[dict[str, Any]], marker: str) -> bool:
    """Check whether any saved query/answer contains the test marker."""

    for item in messages:
        query_text = str(item.get("query", ""))
        answer_text = str(item.get("answer", ""))
        if marker in query_text or marker in answer_text:
            return True
    return False


def format_request_contract(config: Config, user: str) -> list[dict[str, Any]]:
    """Return the request interfaces and fields used by this script."""

    return [
        {
            "step": 1,
            "endpoint": f"POST {config.api_url}/chat-messages",
            "headers": ["Authorization: Bearer <DIFY_API_KEY>", "Content-Type: application/json"],
            "body_fields": ["inputs", "query", "response_mode", "user", "conversation_id(optional)"],
            "purpose": "Create the seed conversation and continue the same conversation.",
        },
        {
            "step": 2,
            "endpoint": f"GET {config.api_url}/conversations",
            "headers": ["Authorization: Bearer <DIFY_API_KEY>"],
            "query_fields": ["user", "limit"],
            "purpose": "Verify that the historical conversation list can be retrieved.",
        },
        {
            "step": 3,
            "endpoint": f"GET {config.api_url}/messages",
            "headers": ["Authorization: Bearer <DIFY_API_KEY>"],
            "query_fields": ["user", "conversation_id", "limit"],
            "purpose": "Verify that messages were saved for the selected conversation.",
        },
        {
            "step": 4,
            "user": user,
            "note": "The same user value must be reused for all calls, otherwise Dify history lookup will fail.",
        },
    ]


def run_checks(config: Config, *, user_suffix: str, marker: str, limit: int, verbose: bool) -> dict[str, Any]:
    """Run the end-to-end persistence checks and return a structured report."""

    user = build_test_user(config.app_id, user_suffix)
    seed_prompt = (
        f"Remember this marker exactly: {marker}. "
        "Reply with ONLY the marker text and nothing else."
    )
    followup_prompt = "What marker did I ask you to remember? Reply with ONLY the exact marker text."

    first_chat = post_chat_message(config, user=user, query_text=seed_prompt, verbose=verbose)
    conversation_id = str(first_chat.get("conversation_id", "")).strip()
    first_answer = str(first_chat.get("answer", "")).strip()
    if not conversation_id:
        raise DifyApiError("chat-messages response did not contain conversation_id")

    conversations_payload = list_conversations(config, user=user, limit=limit, verbose=verbose)
    history_list_passed = conversation_exists(conversations_payload, conversation_id)

    first_messages_payload = list_messages(
        config,
        user=user,
        conversation_id=conversation_id,
        limit=limit,
        verbose=verbose,
    )
    first_messages = extract_messages(first_messages_payload)
    history_saved_passed = bool(first_messages) and message_history_contains_marker(first_messages, marker)

    second_chat = post_chat_message(
        config,
        user=user,
        query_text=followup_prompt,
        conversation_id=conversation_id,
        verbose=verbose,
    )
    second_conversation_id = str(second_chat.get("conversation_id", "")).strip()
    second_answer = str(second_chat.get("answer", "")).strip()

    second_messages_payload = list_messages(
        config,
        user=user,
        conversation_id=conversation_id,
        limit=limit,
        verbose=verbose,
    )
    second_messages = extract_messages(second_messages_payload)
    continued_same_conversation = second_conversation_id == conversation_id
    message_count_grew = len(second_messages) >= len(first_messages)
    semantic_recall_passed = marker in second_answer
    continue_context_passed = continued_same_conversation and message_count_grew and semantic_recall_passed

    checks = [
        CheckResult(
            name="历史会话列表获取",
            passed=history_list_passed,
            details=(
                f"conversation_id={conversation_id} "
                f"{'found' if history_list_passed else 'not found'} in GET /conversations"
            ),
        ),
        CheckResult(
            name="历史会话消息保存",
            passed=history_saved_passed,
            details=(
                f"message_count={len(first_messages)}, marker_saved={history_saved_passed}"
            ),
        ),
        CheckResult(
            name="基于历史上下文继续对话",
            passed=continue_context_passed,
            details=(
                f"same_conversation={continued_same_conversation}, "
                f"message_count_before={len(first_messages)}, message_count_after={len(second_messages)}, "
                f"answer_contains_marker={semantic_recall_passed}"
            ),
        ),
    ]

    return {
        "config": {
            "api_url": config.api_url,
            "app_id": config.app_id,
            "user": user,
            "env_file": str(DEFAULT_ENV_FILE),
        },
        "requests": format_request_contract(config, user),
        "seed": {
            "conversation_id": conversation_id,
            "seed_prompt": seed_prompt,
            "first_answer": first_answer,
            "followup_prompt": followup_prompt,
            "second_answer": second_answer,
        },
        "checks": [check.__dict__ for check in checks],
        "raw_summaries": {
            "conversations_count": len(conversations_payload.get("data", []))
            if isinstance(conversations_payload.get("data"), list)
            else None,
            "messages_count_initial": len(first_messages),
            "messages_count_after_followup": len(second_messages),
        },
    }


def print_text_summary(report: dict[str, Any]) -> None:
    """Print a human-readable report."""

    print("Dify conversation persistence smoke test")
    print("=")
    print(f"API URL: {report['config']['api_url']}")
    print(f"App ID: {report['config']['app_id']}")
    print(f"Test User: {report['config']['user']}")
    print(f"Seed Conversation ID: {report['seed']['conversation_id']}")
    print()
    print("Request interfaces and fields:")
    for item in report["requests"]:
        print(json.dumps(item, ensure_ascii=False))
    print()
    print("Check results:")
    for item in report["checks"]:
        marker = "PASS" if item["passed"] else "FAIL"
        print(f"- [{marker}] {item['name']}: {item['details']}")
    print()
    print("Seed answers:")
    print(f"- First answer: {report['seed']['first_answer']}")
    print(f"- Second answer: {report['seed']['second_answer']}")


def main() -> int:
    """Entry point for the smoke test CLI."""

    parser = build_parser()
    args = parser.parse_args()

    try:
        config = load_config(Path(args.env_file).expanduser().resolve())
        report = run_checks(
            config,
            user_suffix=args.user_suffix,
            marker=args.marker,
            limit=args.limit,
            verbose=bool(args.verbose),
        )
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except DifyApiError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    failures = [item for item in report["checks"] if not item["passed"]]
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_text_summary(report)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
