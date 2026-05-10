"""Tests for the manual local document ingestion script."""

from __future__ import annotations

import importlib
import json
import os
import subprocess
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from qdrant_client.http.exceptions import UnexpectedResponse

from app.config import get_settings
from app.db.qdrant_client import QdrantStore
from app.main import app


BACKEND_ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = BACKEND_ROOT / "models" / "Qwen3-Embedding-0.6B"
SCRIPT_PATH = BACKEND_ROOT / "scripts" / "ingest_local_documents.py"
PYTHON_PATH = BACKEND_ROOT / ".venv" / "Scripts" / "python.exe"


def _make_store(collection_name: str) -> QdrantStore:
    return QdrantStore(
        url="http://127.0.0.1:6333",
        api_key="",
        collection_name=collection_name,
        timeout=5.0,
    )


def _run_script(*args: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(PYTHON_PATH), str(SCRIPT_PATH), *args],
        cwd=str(BACKEND_ROOT),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def _require_qdrant(store: QdrantStore) -> None:
    """Skip the integration test when the local Qdrant service is unavailable."""

    try:
        store._client.get_collections()
    except (UnexpectedResponse, OSError) as exc:
        pytest.skip(f"Qdrant is unavailable for integration test: {exc}")


def test_manual_ingest_script_loads_md_txt_and_pdf_into_qdrant(tmp_path, monkeypatch) -> None:
    """Script should ingest local markdown, text, and PDF files into a Qdrant collection."""

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."
    monkeypatch.setenv("DIFY_EXTERNAL_API_KEY", "")
    collection_name = f"documents_script_{uuid4().hex[:8]}"
    store = _make_store(collection_name)
    _require_qdrant(store)

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "qdrant.md").write_text(
        "# Qdrant Guide\n\nQdrant stores vectors for semantic search.",
        encoding="utf-8",
    )
    (docs_dir / "fastapi.txt").write_text(
        "FastAPI powers the retrieval backend service.",
        encoding="utf-8",
    )

    # Create a minimal born-digital PDF for testing
    fitz = importlib.import_module("fitz")
    pdf_doc = fitz.open()
    pdf_page = pdf_doc.new_page()
    pdf_page.insert_text((72, 72), "Local embedding models produce dense vectors for retrieval.", fontsize=12)
    pdf_doc.save(str(docs_dir / "embedding.pdf"))
    pdf_doc.close()

    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:6333")
    monkeypatch.setenv("QDRANT_COLLECTION_NAME", collection_name)
    monkeypatch.setenv("QWEN_EMBEDDING_MODEL_DIR", str(MODEL_DIR))
    get_settings.cache_clear()

    env = os.environ.copy()
    env.update({
        "QDRANT_URL": "http://127.0.0.1:6333",
        "QDRANT_COLLECTION_NAME": collection_name,
        "QWEN_EMBEDDING_MODEL_DIR": str(MODEL_DIR),
    })

    try:
        result = _run_script(str(docs_dir), env=env)
        assert result.returncode == 0, result.stderr
        payload = json.loads(result.stdout)
        assert payload["ingested_count"] == 3
        assert payload["collection_name"] == collection_name
        assert payload["chunk_target_tokens"] == 384

        client = TestClient(app)
        response = client.post(
            "/api/retrieval",
            json={
                "query": "Which component stores vectors?",
                "retrieval_setting": {"top_k": 1, "score_threshold": 0.0},
            },
        )

        assert response.status_code == 200
        first = response.json()["records"][0]
        assert first["metadata"]["source_type"] in {"markdown", "text", "pdf"}
        assert first["metadata"]["file_name"] in {"qdrant.md", "fastapi.txt", "embedding.pdf"}
        assert "continuity_score_prev" in first["metadata"]
    finally:
        store.delete_collection()
        get_settings.cache_clear()


def test_manual_ingest_script_fails_for_empty_directory(tmp_path, monkeypatch) -> None:
    """Script should reject directories without supported files."""

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env.update({
        "QDRANT_URL": "http://127.0.0.1:6333",
        "QDRANT_COLLECTION_NAME": f"documents_script_{uuid4().hex[:8]}",
        "QWEN_EMBEDDING_MODEL_DIR": str(MODEL_DIR),
    })

    result = _run_script(str(empty_dir), env=env)

    assert result.returncode == 2
    assert "No supported .md, .txt, or .pdf files found" in result.stderr
