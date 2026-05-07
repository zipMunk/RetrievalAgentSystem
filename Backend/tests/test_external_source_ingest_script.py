"""Tests for external source ingestion CLI script."""

from __future__ import annotations

import sys
from pathlib import Path
import subprocess


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "ingest_external_sources.py"


def test_external_ingest_script_rejects_empty_source_args() -> None:
    """Script should fail fast when no external source arguments are provided."""

    assert SCRIPT_PATH.exists()

    command = [
        sys.executable,
        str(SCRIPT_PATH),
        "--source-mode",
        "ab",
    ]
    result = subprocess.run(command, capture_output=True, text=True)

    assert result.returncode == 2
    assert "No external documents loaded" in result.stderr


def test_external_ingest_script_fails_when_url_file_missing() -> None:
    """Script should report error when URL file path does not exist."""

    assert SCRIPT_PATH.exists()

    command = [
        sys.executable,
        str(SCRIPT_PATH),
        "--source-mode",
        "a",
        "--open-doc-urls-file",
        "missing_urls_list.txt",
        "--dry-run",
    ]
    result = subprocess.run(command, capture_output=True, text=True)

    assert result.returncode != 0
    assert "URL file not found" in result.stderr
