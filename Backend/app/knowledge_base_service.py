"""Knowledge base management service."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable

from app.config import Settings
from app.db.qdrant_client import QdrantStore
from app.knowledge_base_store import KnowledgeBaseStore
from app.pipeline.file_loader import build_documents_from_files, discover_supported_files
from app.pipeline.ingest import ingest_documents

ProgressCallback = Callable[[str, str], None]


def _document_metadata(document: dict[str, Any]) -> dict[str, Any]:
    """Return a normalized mutable metadata object for a document payload."""

    raw_metadata = document.get("metadata")
    if isinstance(raw_metadata, dict):
        return dict(raw_metadata)
    return {}


def _loaded_document_count(documents: list[dict[str, Any]]) -> int:
    """Count unique source documents represented by a chunked document list."""

    source_doc_ids = {
        str(metadata.get("source_doc_id"))
        for document in documents
        for metadata in [_document_metadata(document)]
        if metadata.get("source_doc_id")
    }
    return len(source_doc_ids) or len(documents)


@dataclass(frozen=True)
class KnowledgeBaseIngestResult:
    knowledge_base: dict[str, Any]
    loaded_files: int
    document_count: int
    chunk_count: int


class KnowledgeBaseService:
    """Manage private knowledge bases backed by local Qdrant collections."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        registry_path = Path(settings.knowledge_base_registry_path)
        self._store = KnowledgeBaseStore(registry_path)

    def list_knowledge_bases(self) -> list[dict[str, Any]]:
        return self._store.list_all()

    def create_knowledge_base(self, name: str, description: str) -> dict[str, Any]:
        return self._store.create(name=name, description=description)

    def get_knowledge_base(self, knowledge_base_id: str) -> dict[str, Any] | None:
        return self._store.get(knowledge_base_id)

    def resolve_collection_name(self, knowledge_id: str | None) -> str:
        """Resolve collection name from knowledge id or fall back to default."""

        if not knowledge_id:
            return self._settings.qdrant_collection_name

        by_id = self._store.get(knowledge_id)
        if by_id:
            return str(by_id["collection_name"])

        by_slug = self._store.get_by_slug(knowledge_id)
        if by_slug:
            return str(by_slug["collection_name"])

        return self._settings.qdrant_collection_name

    def delete_knowledge_base(self, knowledge_base_id: str) -> dict[str, Any] | None:
        kb = self._store.delete(knowledge_base_id)
        if not kb:
            return None

        qdrant = QdrantStore(
            url=self._settings.qdrant_url,
            api_key=self._settings.qdrant_api_key,
            collection_name=str(kb["collection_name"]),
            timeout=self._settings.qdrant_timeout,
            grpc_port=self._settings.qdrant_grpc_port,
        )
        qdrant.delete_collection()
        return kb

    def ingest_directory(
        self,
        knowledge_base_id: str,
        source_dir: str,
    ) -> KnowledgeBaseIngestResult:
        kb = self._store.get(knowledge_base_id)
        if not kb:
            raise ValueError("Knowledge base not found.")

        source_path = Path(source_dir).expanduser().resolve()
        if not source_path.exists() or not source_path.is_dir():
            raise ValueError("Source directory not found.")

        files = discover_supported_files([source_path])
        if not files:
            raise ValueError("No supported markdown, text, or PDF files found.")

        documents = build_documents_from_files(
            files,
            base_dir=source_path,
            model_dir=self._settings.qwen_embedding_model_dir,
            chunk_target_tokens=self._settings.chunk_target_tokens,
            chunk_max_tokens=self._settings.chunk_max_tokens,
            chunk_overlap_tokens=self._settings.chunk_overlap_tokens,
        )
        if not documents:
            raise ValueError("No ingestible documents were generated.")

        loaded_document_count = _loaded_document_count(documents)

        for document in documents:
            metadata = _document_metadata(document)
            metadata["knowledge_base_id"] = kb["id"]
            metadata["knowledge_base_slug"] = kb["slug"]
            metadata["knowledge_base_name"] = kb["name"]
            document["metadata"] = metadata

        ingest_documents(
            documents=documents,
            collection_name=str(kb["collection_name"]),
            qdrant_url=self._settings.qdrant_url,
            api_key=self._settings.qdrant_api_key,
            model_dir=self._settings.qwen_embedding_model_dir,
            timeout=self._settings.qdrant_timeout,
            vector_size=self._settings.qdrant_vector_size,
            max_length=self._settings.qwen_embedding_max_length,
            grpc_port=self._settings.qdrant_grpc_port,
        )

        updated = self._store.update_stats(
            knowledge_base_id,
            document_increment=loaded_document_count,
            chunk_increment=len(documents),
        )
        if updated:
            kb = updated

        return KnowledgeBaseIngestResult(
            knowledge_base=kb,
            loaded_files=loaded_document_count,
            document_count=loaded_document_count,
            chunk_count=len(documents),
        )

    def ingest_uploaded_files(
        self,
        knowledge_base_id: str,
        files: list[dict[str, Any]],
        progress: ProgressCallback | None = None,
    ) -> KnowledgeBaseIngestResult:
        """Ingest uploaded markdown/text/PDF files into a private knowledge base."""

        kb = self._store.get(knowledge_base_id)
        if not kb:
            raise ValueError("Knowledge base not found.")
        if not files:
            raise ValueError("No uploaded files were provided.")

        if progress:
            progress("validating", "正在校验上传文件类型、PDF 文件头和可入库内容。")

        with TemporaryDirectory(prefix=f"kb-{knowledge_base_id[:8]}-") as temp_dir:
            temp_root = Path(temp_dir)
            written_paths: list[Path] = []
            for file_item in files:
                file_name = Path(str(file_item.get("name") or "")).name or "document.txt"
                suffix = Path(file_name).suffix.lower()
                if suffix not in {".md", ".txt", ".pdf"}:
                    continue

                raw_content = file_item.get("content")
                if not isinstance(raw_content, (bytes, bytearray)):
                    continue

                file_bytes = bytes(raw_content)
                content_type = str(file_item.get("content_type") or "").lower()
                if suffix == ".pdf":
                    if content_type not in {"", "application/octet-stream", "application/pdf", "application/x-pdf"}:
                        continue
                    if not file_bytes.startswith(b"%PDF-"):
                        continue

                target_path = temp_root / file_name
                target_path.write_bytes(file_bytes)
                written_paths.append(target_path)

            files_to_ingest = discover_supported_files(written_paths)
            if not files_to_ingest:
                raise ValueError("Only .md, .txt, and .pdf files are supported for ingestion.")

            if progress:
                progress("parsing", "正在解析 PDF / Markdown / 文本文档，并提取标题与正文。")

            documents = build_documents_from_files(
                files_to_ingest,
                base_dir=temp_root,
                model_dir=self._settings.qwen_embedding_model_dir,
                chunk_target_tokens=self._settings.chunk_target_tokens,
                chunk_max_tokens=self._settings.chunk_max_tokens,
                chunk_overlap_tokens=self._settings.chunk_overlap_tokens,
                progress=progress,
            )
            if not documents:
                raise ValueError("No ingestible documents were generated.")

            loaded_document_count = _loaded_document_count(documents)

            for document in documents:
                metadata = _document_metadata(document)
                metadata["knowledge_base_id"] = kb["id"]
                metadata["knowledge_base_slug"] = kb["slug"]
                metadata["knowledge_base_name"] = kb["name"]
                document["metadata"] = metadata

            ingest_documents(
                documents=documents,
                collection_name=str(kb["collection_name"]),
                qdrant_url=self._settings.qdrant_url,
                api_key=self._settings.qdrant_api_key,
                model_dir=self._settings.qwen_embedding_model_dir,
                timeout=self._settings.qdrant_timeout,
                vector_size=self._settings.qdrant_vector_size,
                max_length=self._settings.qwen_embedding_max_length,
                grpc_port=self._settings.qdrant_grpc_port,
                progress=progress,
            )

            updated = self._store.update_stats(
                knowledge_base_id,
                document_increment=loaded_document_count,
                chunk_increment=len(documents),
            )
            if updated:
                kb = updated

            return KnowledgeBaseIngestResult(
                knowledge_base=kb,
                loaded_files=loaded_document_count,
                document_count=loaded_document_count,
                chunk_count=len(documents),
            )
