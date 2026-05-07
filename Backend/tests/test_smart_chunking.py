"""Tests for structure-aware token chunking."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, cast

from app.pipeline.file_loader import build_documents_from_files


BACKEND_ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = BACKEND_ROOT / "models" / "Qwen3-Embedding-0.6B"
SCRIPT_PATH = BACKEND_ROOT / "scripts" / "ingest_local_documents.py"
PYTHON_PATH = BACKEND_ROOT / ".venv" / "Scripts" / "python.exe"


def _run_script(*args: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(PYTHON_PATH), str(SCRIPT_PATH), *args],
        cwd=str(BACKEND_ROOT),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_build_documents_from_files_splits_markdown_by_structure_and_tokens(tmp_path) -> None:
    """Markdown input should become multiple chunked documents with structure metadata."""

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."
    file_path = tmp_path / "guide.md"
    file_path.write_text(
        "# Retrieval Guide\n\n"
        "## Qdrant Section\n\n"
        + ("Qdrant enables semantic search over vectors. " * 60)
        + "\n\n## FastAPI Section\n\n"
        + ("FastAPI serves the retrieval backend API. " * 60),
        encoding="utf-8",
    )

    documents = build_documents_from_files(
        [file_path],
        base_dir=tmp_path,
        model_dir=MODEL_DIR,
        chunk_max_tokens=48,
        chunk_overlap_tokens=8,
    )

    typed_documents = [cast(dict[str, Any], document) for document in documents]
    assert len(documents) > 2
    assert {cast(dict[str, Any], doc["metadata"])["source_doc_id"] for doc in typed_documents}
    assert {cast(dict[str, Any], doc["metadata"])["chunk_count"] for doc in typed_documents} == {len(documents)}
    assert all(cast(dict[str, Any], doc["metadata"])["chunk_token_count"] <= 48 for doc in typed_documents)
    assert any(cast(dict[str, Any], doc["metadata"])["section_title"] == "Qdrant Section" for doc in typed_documents)
    assert any(cast(dict[str, Any], doc["metadata"])["section_title"] == "FastAPI Section" for doc in typed_documents)
    assert all("continuity_score_prev" in cast(dict[str, Any], doc["metadata"]) for doc in typed_documents)
    assert all("continuity_score_next" in cast(dict[str, Any], doc["metadata"]) for doc in typed_documents)


def test_manual_ingest_dry_run_reports_chunk_count(tmp_path) -> None:
    """Dry run should report chunk count when one file is split into multiple chunks."""

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "long.txt").write_text(
        " ".join(["semantic-search"] * 400),
        encoding="utf-8",
    )

    env = os.environ.copy()
    env.update({
        "QWEN_EMBEDDING_MODEL_DIR": str(MODEL_DIR),
    })

    result = _run_script(
        str(docs_dir),
        "--dry-run",
        "--chunk-max-tokens",
        "48",
        "--chunk-overlap-tokens",
        "8",
        env=env,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["file_count"] == 1
    assert payload["chunk_count"] > payload["file_count"]
    assert payload["chunk_target_tokens"] == 48
    assert payload["chunk_max_tokens"] == 48
    assert payload["chunk_overlap_tokens"] == 8
