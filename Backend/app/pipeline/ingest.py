"""Ingestion pipeline from text documents to Qdrant points."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from app.db.qdrant_client import QdrantStore
from app.embedding.qwen import get_local_qwen_embedder

ProgressCallback = Callable[[str, str], None]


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
    progress: ProgressCallback | None = None,
) -> int:
    """Embed documents and upsert them into Qdrant."""

    if not documents:
        return 0

    if progress:
        progress("embedding", f"正在加载嵌入模型，并为 {len(documents)} 个检索切片生成向量。")
    embedder = get_local_qwen_embedder(str(model_dir), max_length=max_length)
    texts = [str(document["content"]) for document in documents]
    vectors = embedder.encode(texts)

    if progress:
        progress("indexing", f"向量生成完成，正在写入 Qdrant 集合 {collection_name}。")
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


def ingest_files(
    file_paths: list[Path],
    collection_name: str,
    qdrant_url: str,
    model_dir: str | Path,
    api_key: str = "",
    timeout: float = 5.0,
    vector_size: int = 1024,
    max_length: int = 512,
    grpc_port: int = 6334,
    base_dir: str | Path | None = None,
    chunk_target_tokens: int = 384,
    chunk_max_tokens: int = 512,
    chunk_overlap_tokens: int = 64,
    progress: ProgressCallback | None = None,
) -> int:
    """Load local files, build chunks, and ingest them into Qdrant."""

    from app.pipeline.file_loader import build_documents_from_files

    documents = build_documents_from_files(
        file_paths,
        base_dir=base_dir,
        model_dir=model_dir,
        chunk_target_tokens=chunk_target_tokens,
        chunk_max_tokens=chunk_max_tokens,
        chunk_overlap_tokens=chunk_overlap_tokens,
        progress=progress,
    )
    return ingest_documents(
        documents=documents,
        collection_name=collection_name,
        qdrant_url=qdrant_url,
        model_dir=model_dir,
        api_key=api_key,
        timeout=timeout,
        vector_size=vector_size,
        max_length=max_length,
        grpc_port=grpc_port,
        progress=progress,
    )
