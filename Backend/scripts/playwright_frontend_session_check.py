#!/usr/bin/env python3
"""Browser-based frontend session regression check using Playwright.

This script validates the real frontend behavior through http://127.0.0.1:3000:
1. Start a new chat from the welcome screen.
2. Send two messages in the first conversation and verify the page does not reset.
3. Verify the conversation title appears in the sidebar.
4. Create a second conversation and send one message.
5. Switch back to the first conversation and verify history is restored.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASE_URL = "http://127.0.0.1:3000"
DEFAULT_BROWSER_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
OUTPUT_DIR = REPO_ROOT / "Backend" / "data" / "review_exports"

START_CHAT_TEXT = "\u5f00\u59cb\u5bf9\u8bdd"
NEW_CHAT_TEXT = "\u65b0\u5bf9\u8bdd"
WELCOME_TEXT = "\u6b22\u8fce\u4f7f\u7528"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Playwright browser validation for frontend sessions.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Frontend base URL.")
    parser.add_argument("--browser-path", default=DEFAULT_BROWSER_PATH, help="Browser executable path.")
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode.")
    parser.add_argument("--turn-timeout-ms", type=int, default=240_000, help="Timeout for one Dify-backed turn.")
    return parser


def click_visible_cursor_text(page, text: str, *, top_only: bool = False) -> dict[str, Any]:
    return page.evaluate(
        """
        ({ text, topOnly }) => {
          const candidates = Array.from(document.querySelectorAll('div.cursor-pointer'));
          const target = candidates.find((el) => {
            const rect = el.getBoundingClientRect();
            const body = (el.textContent || '').trim();
            return body.includes(text)
              && rect.width > 0
              && rect.height > 0
              && (!topOnly || rect.y < 140);
          });
          if (!target) {
            return {
              ok: false,
              candidates: candidates.slice(0, 40).map((el) => {
                const rect = el.getBoundingClientRect();
                return {
                  text: (el.textContent || '').trim(),
                  rect: [rect.x, rect.y, rect.width, rect.height],
                };
              }),
            };
          }
          target.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }));
          const rect = target.getBoundingClientRect();
          return { ok: true, text: target.textContent, rect: [rect.x, rect.y, rect.width, rect.height] };
        }
        """,
        {"text": text, "topOnly": top_only},
    )


def fetch_sessions(page) -> dict[str, Any]:
    return page.evaluate(
        """
        async () => {
          const response = await fetch('/api/sessions', { credentials: 'include' });
          return { status: response.status, body: await response.json().catch(() => ({})) };
        }
        """,
    )


def fetch_session(page, session_id: str) -> dict[str, Any]:
    return page.evaluate(
        """
        async ({ sessionId }) => {
          const response = await fetch(`/api/sessions/${sessionId}`, { credentials: 'include' });
          return { status: response.status, body: await response.json().catch(() => ({})) };
        }
        """,
        {"sessionId": session_id},
    )


def click_start_chat_if_needed(page) -> None:
    if page.locator("textarea:not([aria-hidden='true'])").count():
        return

    result = click_visible_cursor_text(page, START_CHAT_TEXT)
    if not result.get("ok"):
        raise AssertionError(f"Start chat button not found: {result}")
    page.wait_for_timeout(1500)


def send_message(page, message: str, timeout_ms: int) -> None:
    textbox = page.locator("textarea:not([aria-hidden='true'])").first
    textbox.wait_for(state="visible", timeout=30_000)
    textbox.click()
    textbox.fill(message)
    with page.expect_response(
        lambda res: "/api/chat-messages" in res.url and 200 <= res.status < 300,
        timeout=timeout_ms,
    ):
        textbox.press("Enter")
    page.get_by_text(message, exact=False).first.wait_for(state="visible", timeout=30_000)


def wait_for_session_state(
    page,
    *,
    title_contains: str,
    min_messages: int,
    timeout_ms: int,
) -> dict[str, Any]:
    deadline = time.time() + (timeout_ms / 1000)
    last_payload: dict[str, Any] = {}
    while time.time() < deadline:
        sessions_payload = fetch_sessions(page)
        last_payload = sessions_payload
        items = sessions_payload.get("body", {}).get("items") or []
        match = next(
            (
                item
                for item in items
                if title_contains in str(item.get("title") or item.get("name") or "")
                and int(item.get("message_count") or 0) >= min_messages
            ),
            None,
        )
        if match:
            detail = fetch_session(page, str(match["id"]))
            messages = detail.get("body", {}).get("messages") or []
            if len(messages) >= min_messages:
                return match
        page.wait_for_timeout(1500)

    raise TimeoutError(f"Session state did not reach title={title_contains!r}, messages>={min_messages}. Last={last_payload}")


def assert_text_visible(page, text: str, timeout_ms: int = 30_000) -> None:
    page.get_by_text(text, exact=False).first.wait_for(state="visible", timeout=timeout_ms)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")

    args = build_parser().parse_args()
    browser_path = Path(args.browser_path)
    if not browser_path.exists():
        raise FileNotFoundError(f"Browser executable not found: {browser_path}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    screenshot_path = OUTPUT_DIR / "playwright-frontend-session-check.png"
    summary_path = OUTPUT_DIR / "playwright-frontend-session-check.json"

    first_prompt = "semantic retrieval definition"
    second_prompt = "vector database meaning"
    third_prompt = "fastapi backend role"

    summary: dict[str, object] = {
        "base_url": args.base_url,
        "browser_path": str(browser_path),
        "first_prompt": first_prompt,
        "second_prompt": second_prompt,
        "third_prompt": third_prompt,
        "checks": [],
    }

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=str(browser_path), headless=args.headless)
            context = browser.new_context(viewport={"width": 1440, "height": 1200})
            page = context.new_page()
            console_messages: list[str] = []
            request_failures: list[str] = []
            response_log: list[str] = []
            page.on("console", lambda msg: console_messages.append(f"{msg.type}: {msg.text}"))
            page.on("requestfailed", lambda req: request_failures.append(f"{req.method} {req.url} -> {req.failure}"))
            page.on("response", lambda res: response_log.append(f"{res.status} {res.request.method} {res.url}"))

            page.goto(args.base_url, wait_until="domcontentloaded", timeout=60_000)
            page.wait_for_load_state("networkidle", timeout=30_000)

            summary["page_title"] = page.title()
            assert_text_visible(page, WELCOME_TEXT, 30_000)
            summary["checks"].append("welcome-visible")

            click_start_chat_if_needed(page)
            page.wait_for_timeout(1000)
            summary["post_start_visible_textareas"] = page.locator("textarea:not([aria-hidden='true'])").count()
            if not summary["post_start_visible_textareas"]:
                raise AssertionError("Chat textarea did not become visible after start.")

            send_message(page, first_prompt, args.turn_timeout_ms)
            conv_a = wait_for_session_state(
                page,
                title_contains=first_prompt[:48],
                min_messages=2,
                timeout_ms=args.turn_timeout_ms,
            )
            summary["checks"].append("first-message-sent-without-reset")
            summary["first_conversation"] = conv_a

            send_message(page, second_prompt, args.turn_timeout_ms)
            conv_a = wait_for_session_state(
                page,
                title_contains=first_prompt[:48],
                min_messages=4,
                timeout_ms=args.turn_timeout_ms,
            )
            assert_text_visible(page, second_prompt, 60_000)
            summary["checks"].append("second-message-sent")
            summary["checks"].append("first-title-visible-in-sidebar")

            new_chat_result = click_visible_cursor_text(page, NEW_CHAT_TEXT, top_only=True)
            if not new_chat_result.get("ok"):
                raise AssertionError(f"New chat button not found: {new_chat_result}")
            page.wait_for_timeout(1500)
            click_start_chat_if_needed(page)
            send_message(page, third_prompt, args.turn_timeout_ms)
            conv_b = wait_for_session_state(
                page,
                title_contains=third_prompt[:48],
                min_messages=2,
                timeout_ms=args.turn_timeout_ms,
            )
            summary["checks"].append("second-conversation-created")
            summary["second_conversation"] = conv_b

            click_result = click_visible_cursor_text(page, str(conv_a["title"]))
            if not click_result.get("ok"):
                raise AssertionError(f"Could not switch back to first conversation: {click_result}")
            assert_text_visible(page, first_prompt, 60_000)
            assert_text_visible(page, second_prompt, 60_000)
            summary["checks"].append("history-restored-after-switch")

            page.screenshot(path=str(screenshot_path), full_page=True)
            summary["screenshot"] = str(screenshot_path)
            summary["responses"] = response_log[-80:]
            summary["console"] = console_messages[-100:]
            summary["request_failures"] = request_failures[-50:]
            summary["result"] = "passed"

            context.close()
            browser.close()

    except (AssertionError, PlaywrightTimeoutError, TimeoutError) as exc:
        summary["result"] = "failed"
        summary["error"] = str(exc)
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(summary_path)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 1

    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(summary_path)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
