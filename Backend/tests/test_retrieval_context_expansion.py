"""Tests for retrieval-time adjacent chunk context expansion."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
import httpx

from app.config import get_settings
from app.db.qdrant_client import QdrantStore
from app.main import app
from app.pipeline.ingest import ingest_documents
import pytest


BACKEND_ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = BACKEND_ROOT / "models" / "Qwen3-Embedding-0.6B"


def _make_store(collection_name: str) -> QdrantStore:
    return QdrantStore(
        url="http://127.0.0.1:6333",
        api_key="",
        collection_name=collection_name,
        timeout=5.0,
    )


def _qdrant_http_is_healthy() -> bool:
    try:
        response = httpx.get("http://127.0.0.1:6333/healthz", timeout=2.0)
        return response.status_code == 200
    except Exception:
        return False


def test_retrieval_expands_adjacent_chunks_when_continuity_is_high(monkeypatch) -> None:
    """High continuity should expand the anchor chunk with adjacent neighbors."""

    if not _qdrant_http_is_healthy():
        pytest.skip("Qdrant service is not available for integration test")

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."
    collection_name = f"qdrant_expand_{uuid4().hex[:8]}"
    store = _make_store(collection_name)
    source_doc_id = str(uuid4())

    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:6333")
    monkeypatch.setenv("QDRANT_COLLECTION_NAME", collection_name)
    monkeypatch.setenv("QWEN_EMBEDDING_MODEL_DIR", str(MODEL_DIR))
    get_settings.cache_clear()

    documents = [
        {
            "id": str(uuid4()),
            "title": "Chunk 0",
            "content": "Qdrant stores vectors in named collections.",
            "metadata": {
                "source_doc_id": source_doc_id,
                "chunk_index": 0,
                "chunk_count": 3,
                "continuity_score_prev": None,
                "continuity_score_next": 0.95,
            },
        },
        {
            "id": str(uuid4()),
            "title": "Chunk 1",
            "content": "Semantic search retrieves the nearest vectors for a query.",
            "metadata": {
                "source_doc_id": source_doc_id,
                "chunk_index": 1,
                "chunk_count": 3,
                "continuity_score_prev": 0.95,
                "continuity_score_next": 0.93,
            },
        },
        {
            "id": str(uuid4()),
            "title": "Chunk 2",
            "content": "The retrieval API returns records to the caller.",
            "metadata": {
                "source_doc_id": source_doc_id,
                "chunk_index": 2,
                "chunk_count": 3,
                "continuity_score_prev": 0.93,
                "continuity_score_next": None,
            },
        },
    ]

    try:
        ingest_documents(
            documents=documents,
            collection_name=collection_name,
            qdrant_url="http://127.0.0.1:6333",
            model_dir=MODEL_DIR,
        )

        client = TestClient(app)
        response = client.post(
            "/api/retrieval",
            json={
                "query": "nearest vectors for a query",
                "retrieval_setting": {"top_k": 1, "score_threshold": 0.0},
            },
        )

        assert response.status_code == 200
        first = response.json()["records"][0]
        assert "Qdrant stores vectors in named collections." in first["content"]
        assert "Semantic search retrieves the nearest vectors for a query." in first["content"]
        assert "The retrieval API returns records to the caller." in first["content"]
        assert first["metadata"]["context_expanded"] is True
        assert first["metadata"]["expanded_chunk_indices"] == [0, 1, 2]
        assert first["metadata"]["anchor_chunk_index"] == 1
    finally:
        store.delete_collection()
        get_settings.cache_clear()


def test_retrieval_keeps_anchor_only_when_continuity_is_low(monkeypatch) -> None:
    """Low continuity should keep the retrieved anchor chunk isolated."""

    if not _qdrant_http_is_healthy():
        pytest.skip("Qdrant service is not available for integration test")

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."
    collection_name = f"qdrant_expand_{uuid4().hex[:8]}"
    store = _make_store(collection_name)
    source_doc_id = str(uuid4())

    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:6333")
    monkeypatch.setenv("QDRANT_COLLECTION_NAME", collection_name)
    monkeypatch.setenv("QWEN_EMBEDDING_MODEL_DIR", str(MODEL_DIR))
    get_settings.cache_clear()

    documents = [
        {
            "id": str(uuid4()),
            "title": "Chunk 0",
            "content": "Qdrant stores vectors in named collections.",
            "metadata": {
                "source_doc_id": source_doc_id,
                "chunk_index": 0,
                "chunk_count": 3,
                "continuity_score_prev": None,
                "continuity_score_next": 0.15,
            },
        },
        {
            "id": str(uuid4()),
            "title": "Chunk 1",
            "content": "Semantic search retrieves the nearest vectors for a query.",
            "metadata": {
                "source_doc_id": source_doc_id,
                "chunk_index": 1,
                "chunk_count": 3,
                "continuity_score_prev": 0.15,
                "continuity_score_next": 0.22,
            },
        },
        {
            "id": str(uuid4()),
            "title": "Chunk 2",
            "content": "The retrieval API returns records to the caller.",
            "metadata": {
                "source_doc_id": source_doc_id,
                "chunk_index": 2,
                "chunk_count": 3,
                "continuity_score_prev": 0.22,
                "continuity_score_next": None,
            },
        },
    ]

    try:
        ingest_documents(
            documents=documents,
            collection_name=collection_name,
            qdrant_url="http://127.0.0.1:6333",
            model_dir=MODEL_DIR,
        )

        client = TestClient(app)
        response = client.post(
            "/api/retrieval",
            json={
                "query": "nearest vectors for a query",
                "retrieval_setting": {"top_k": 1, "score_threshold": 0.0},
            },
        )

        assert response.status_code == 200
        first = response.json()["records"][0]
        assert first["content"] == "Semantic search retrieves the nearest vectors for a query."
        assert first["metadata"]["context_expanded"] is False
        assert first["metadata"]["expanded_chunk_indices"] == [1]
    finally:
        store.delete_collection()
        get_settings.cache_clear()
