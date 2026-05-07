"""Ingestion pipeline from text documents to Qdrant points."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.db.qdrant_client import QdrantStore
from app.embedding.qwen import get_local_qwen_embedder


def ingest_documents(
    documents: list[dict[str, Any]],
    collection_name: str,
    qdrant_url: str,
    model_dir: str | Path,
    api_key: str = "",
    timeout: float = 5.0,
    vector_size: int = 1024,
    max_length: int = 512,
    grpc_port: int = 6334,
) -> int:
    """Embed documents and upsert them into Qdrant."""

    if not documents:
        return 0

    embedder = get_local_qwen_embedder(str(model_dir), max_length=max_length)
    texts = [str(document["content"]) for document in documents]
    vectors = embedder.encode(texts)

    store = QdrantStore(
        url=qdrant_url,
        api_key=api_key,
        collection_name=collection_name,
        timeout=timeout,
        grpc_port=grpc_port,
    )
    store.ensure_collection(vector_size=vector_size)
    store.upsert_documents(documents=documents, vectors=vectors)
    return len(documents)
