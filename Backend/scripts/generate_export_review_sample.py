# -*- coding: utf-8 -*-
"""Generate a real local conversation export sample for manual review."""

from __future__ import annotations

import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings
from app.persistence_service import PersistenceService


def main() -> int:
    service = PersistenceService(get_settings())
    session = service.get_or_create_session("review-session")
    conversation = service.create_conversation(
        session_id=session["id"],
        title="Review Export Sample",
        dify_conversation_id="sample-dify-conv",
    )
    service.add_message(
        conversation_id=conversation["id"],
        role="user",
        content="Hello 😀\n\n**Markdown**\n\n```python\nprint('你好')\n```\n\n<html>&json={\"k\":1}",
        metadata={"kind": "sample"},
    )
    service.add_message(
        conversation_id=conversation["id"],
        role="assistant",
        content="Received. Here is a long reply with 中文, emoji 😀, markdown list:\n- item 1\n- item 2\n\nAnd inline JSON: {\"ok\": true}",
        metadata={"kind": "sample-reply"},
    )

    export_dir = Path(__file__).resolve().parents[1] / "data" / "review_exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    json_path = export_dir / "session-export.json"
    markdown_path = export_dir / "session-export.md"

    json_payload = service.export_conversation(conversation["id"], "json")
    markdown_payload = service.export_conversation(conversation["id"], "markdown")

    json_path.write_text(json.dumps(json_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path.write_text(str(markdown_payload), encoding="utf-8")

    print(conversation["id"])
    print(json_path)
    print(markdown_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
