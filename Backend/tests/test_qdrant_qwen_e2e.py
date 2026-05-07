"""End-to-end tests for local Qwen embedding and Qdrant retrieval."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.pipeline.ingest import ingest_documents
from app.db.qdrant_client import QdrantStore


BACKEND_ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = BACKEND_ROOT / "models" / "Qwen3-Embedding-0.6B"


def _make_store(collection_name: str) -> QdrantStore:
    return QdrantStore(
        url="http://127.0.0.1:6333",
        api_key="",
        collection_name=collection_name,
        timeout=5.0,
    )


def test_qdrant_e2e_retrieval_returns_ingested_document(monkeypatch) -> None:
    """API retrieval should return the most relevant ingested document from Qdrant."""

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."
    collection_name = f"qdrant_e2e_{uuid4().hex[:8]}"
    store = _make_store(collection_name)

    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:6333")
    monkeypatch.setenv("QDRANT_COLLECTION_NAME", collection_name)
    monkeypatch.setenv("QWEN_EMBEDDING_MODEL_DIR", str(MODEL_DIR))
    get_settings.cache_clear()

    documents = [
        {
            "id": str(uuid4()),
            "title": "Qdrant Overview",
            "content": "Qdrant is a vector database used for semantic search and nearest-neighbor retrieval.",
            "metadata": {"source": "e2e", "topic": "qdrant"},
        },
        {
            "id": str(uuid4()),
            "title": "FastAPI Overview",
            "content": "FastAPI is the Python web framework used by this retrieval service.",
            "metadata": {"source": "e2e", "topic": "fastapi"},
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
                "query": "Which component stores vectors for semantic search?",
                "retrieval_setting": {"top_k": 2, "score_threshold": 0.0},
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["records"]
        assert body["records"][0]["title"] == "Qdrant Overview"
        assert body["records"][0]["metadata"]["source"] == "e2e"
    finally:
        store.delete_collection()
        get_settings.cache_clear()


def test_qdrant_e2e_retrieval_respects_top_k(monkeypatch) -> None:
    """API retrieval should keep response well-formed and respect top_k for an indexed collection."""

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."
    collection_name = f"qdrant_e2e_{uuid4().hex[:8]}"
    store = _make_store(collection_name)

    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:6333")
    monkeypatch.setenv("QDRANT_COLLECTION_NAME", collection_name)
    monkeypatch.setenv("QWEN_EMBEDDING_MODEL_DIR", str(MODEL_DIR))
    get_settings.cache_clear()

    documents = [
        {
            "id": str(uuid4()),
            "title": "Qdrant Overview",
            "content": "Qdrant is a vector database used for semantic search and nearest-neighbor retrieval.",
            "metadata": {"source": "e2e", "topic": "qdrant"},
        },
        {
            "id": str(uuid4()),
            "title": "FastAPI Overview",
            "content": "FastAPI is the Python web framework used by this retrieval service.",
            "metadata": {"source": "e2e", "topic": "fastapi"},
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
                "query": "What framework powers this backend?",
                "retrieval_setting": {"top_k": 1, "score_threshold": 0.0},
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert len(body["records"]) == 1
        assert set(body["records"][0].keys()) == {"content", "title", "score", "metadata"}
    finally:
        store.delete_collection()
        get_settings.cache_clear()


def test_qdrant_e2e_retrieval_applies_exact_metadata_filter(monkeypatch) -> None:
    """Qdrant retrieval should apply exact-match metadata filters."""

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."
    collection_name = f"qdrant_filter_{uuid4().hex[:8]}"
    store = _make_store(collection_name)

    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:6333")
    monkeypatch.setenv("QDRANT_COLLECTION_NAME", collection_name)
    monkeypatch.setenv("QWEN_EMBEDDING_MODEL_DIR", str(MODEL_DIR))
    get_settings.cache_clear()

    documents = [
        {
            "id": str(uuid4()),
            "title": "Qdrant Filtered",
            "content": "shared retrieval token for exact metadata filter qdrant",
            "metadata": {"source": "e2e", "topic": "qdrant", "priority": 1},
        },
        {
            "id": str(uuid4()),
            "title": "FastAPI Filtered",
            "content": "shared retrieval token for exact metadata filter fastapi",
            "metadata": {"source": "e2e", "topic": "fastapi", "priority": 5},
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
                "query": "shared retrieval token",
                "retrieval_setting": {"top_k": 2, "score_threshold": 0.0},
                "metadata_condition": {"filter": {"topic": "fastapi"}},
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["records"]
        assert all(record["metadata"]["topic"] == "fastapi" for record in body["records"])
    finally:
        store.delete_collection()
        get_settings.cache_clear()


def test_qdrant_e2e_retrieval_applies_range_metadata_filter(monkeypatch) -> None:
    """Qdrant retrieval should apply numeric range metadata filters."""

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."
    collection_name = f"qdrant_filter_{uuid4().hex[:8]}"
    store = _make_store(collection_name)

    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:6333")
    monkeypatch.setenv("QDRANT_COLLECTION_NAME", collection_name)
    monkeypatch.setenv("QWEN_EMBEDDING_MODEL_DIR", str(MODEL_DIR))
    get_settings.cache_clear()

    documents = [
        {
            "id": str(uuid4()),
            "title": "Low Priority",
            "content": "shared retrieval token with low priority",
            "metadata": {"source": "e2e", "topic": "shared", "priority": 1},
        },
        {
            "id": str(uuid4()),
            "title": "High Priority",
            "content": "shared retrieval token with high priority",
            "metadata": {"source": "e2e", "topic": "shared", "priority": 5},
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
                "query": "shared retrieval token",
                "retrieval_setting": {"top_k": 2, "score_threshold": 0.0},
                "metadata_condition": {"filter": {"priority": {"gte": 5}}},
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["records"]
        assert all(record["metadata"]["priority"] >= 5 for record in body["records"])
    finally:
        store.delete_collection()
        get_settings.cache_clear()
