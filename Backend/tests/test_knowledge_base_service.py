"""Tests for knowledge base ingestion edge cases."""

from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.knowledge_base_service import KnowledgeBaseService


BACKEND_ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = BACKEND_ROOT / "models" / "Qwen3-Embedding-0.6B"


def test_ingest_uploaded_files_counts_only_successful_documents(tmp_path, monkeypatch) -> None:
    """Uploaded document counts should exclude invalid PDF payloads."""

    assert MODEL_DIR.exists(), "Local Qwen embedding model must be downloaded before this test runs."

    settings = Settings(
        knowledge_base_registry_path=str(tmp_path / "knowledge_bases.json"),
        qwen_embedding_model_dir=str(MODEL_DIR),
    )
    service = KnowledgeBaseService(settings)
    knowledge_base = service.create_knowledge_base(name="PDF Uploads", description="Test PDF counts")

    def fake_ingest_documents(**kwargs):
        return len(kwargs["documents"])

    monkeypatch.setattr("app.knowledge_base_service.ingest_documents", fake_ingest_documents)

    result = service.ingest_uploaded_files(
        knowledge_base["id"],
        [
            {
                "name": "guide.txt",
                "content": b"Dense embeddings improve semantic retrieval.",
                "content_type": "text/plain",
            },
            {
                "name": "renamed.pdf",
                "content": b"not-a-real-pdf",
                "content_type": "application/pdf",
            },
        ],
    )

    assert result.loaded_files == 1
    assert result.document_count == 1
    assert result.chunk_count >= 1

    updated = service.get_knowledge_base(knowledge_base["id"])
    assert updated is not None
    assert updated["document_count"] == 1
