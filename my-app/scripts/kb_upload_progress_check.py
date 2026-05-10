from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "test-results"
SAMPLE_FILE = RESULTS_DIR / "kb-upload-progress-sample.txt"
ACTIVE_SCREENSHOT = RESULTS_DIR / "kb-real-progress-01-active.png"
FINAL_SCREENSHOT = RESULTS_DIR / "kb-real-progress-02-final.png"
SUMMARY_FILE = RESULTS_DIR / "kb-real-progress-summary.json"


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    console_messages: list[dict[str, str]] = []
    request_failures: list[str] = []
    task_snapshots: list[dict] = []

    with sync_playwright() as p:
      browser = p.chromium.launch(headless=True)
      page = browser.new_page(viewport={"width": 1440, "height": 1100})
      page.on("console", lambda msg: console_messages.append({"type": msg.type, "text": msg.text}))
      page.on("requestfailed", lambda req: request_failures.append(f"{req.method} {req.url}: {req.failure}"))
      page.on("response", lambda response: capture_task_response(response, task_snapshots))

      page.goto("http://127.0.0.1:3000/knowledge-bases", wait_until="networkidle", timeout=60000)
      page.wait_for_selector("text=知识库列表", timeout=30000)

      file_inputs = page.locator('input[type="file"]')
      if file_inputs.count() == 0:
          raise RuntimeError("没有找到知识库文件上传入口")

      first_input = file_inputs.first
      first_input.set_input_files(str(SAMPLE_FILE))

      page.wait_for_selector("text=文档处理进度", timeout=30000)
      page.wait_for_timeout(1200)
      page.screenshot(path=str(ACTIVE_SCREENSHOT), full_page=True)

      final_state = "unknown"
      final_text = ""
      try:
          page.wait_for_selector("text=入库完成", timeout=180000)
          final_state = "done"
      except PlaywrightTimeoutError:
          try:
              page.wait_for_selector("text=文档处理失败", timeout=5000)
              final_state = "error"
          except PlaywrightTimeoutError:
              final_state = "timeout"

      page.wait_for_timeout(800)
      page.screenshot(path=str(FINAL_SCREENSHOT), full_page=True)
      final_text = page.locator("body").inner_text(timeout=10000)

      browser.close()

    summary = {
        "url": "http://127.0.0.1:3000/knowledge-bases",
        "sample_file": str(SAMPLE_FILE),
        "active_screenshot": str(ACTIVE_SCREENSHOT),
        "final_screenshot": str(FINAL_SCREENSHOT),
        "final_state": final_state,
        "task_stages": [item.get("stage") for item in task_snapshots],
        "task_messages": [item.get("message") for item in task_snapshots],
        "checks": {
            "has_progress_title": "文档处理进度" in final_text,
            "has_upload_stage": "上传文件" in final_text,
            "has_parse_stage": "解析文档" in final_text,
            "has_embedding_stage": "生成向量" in final_text,
            "has_qdrant_stage": "写入 Qdrant" in final_text,
            "has_done_or_error": "入库完成" in final_text or "文档处理失败" in final_text,
            "used_backend_task_api": any("/upload-tasks/" in item.get("url", "") for item in task_snapshots),
            "saw_backend_embedding_stage": any(item.get("stage") == "embedding" for item in task_snapshots),
        },
        "console_errors": [item for item in console_messages if item["type"] == "error"],
        "request_failures": request_failures,
    }
    SUMMARY_FILE.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def capture_task_response(response, task_snapshots: list[dict]) -> None:
    if not re.search(r"/upload-tasks/", response.url):
        return
    try:
        payload = response.json()
    except Exception:
        return
    task = payload.get("task") if isinstance(payload, dict) else None
    if isinstance(task, dict):
        task_snapshots.append({
            "url": response.url,
            "status_code": response.status,
            "stage": task.get("stage"),
            "status": task.get("status"),
            "percent": task.get("percent"),
            "message": task.get("message"),
        })


if __name__ == "__main__":
    main()
