"""Run an isolated in-process PDF knowledge-base ingestion validation flow."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest.mock import patch


BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
DEFAULT_PDF_PATH = REPO_ROOT / "SoftwareEngineer-main" / "pdf" / "软件架构变革-云原生与企业级DevOps - 导出.pdf"
MODEL_DIR = BACKEND_ROOT / "models" / "Qwen3-Embedding-0.6B"
OUTPUT_ROOT = BACKEND_ROOT / "test_outputs" / "pdf_ingest_flow"

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


def _preview(text: str, limit: int = 800) -> str:
    return text[:limit]


def _print_stage(title: str, payload: dict[str, Any]) -> None:
    print(f"\n=== {title} ===")
    print(json.dumps(payload, ensure_ascii=True, indent=2))


def _safe_stem(name: str) -> str:
    normalized = [character if character.isalnum() else "_" for character in name]
    stem = "".join(normalized).strip("_")
    return stem or "pdf_document"


def _write_json(output_path: Path, payload: dict[str, Any]) -> None:
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_text(output_path: Path, content: str) -> None:
    output_path.write_text(content, encoding="utf-8")


def _upload_pdf(client, knowledge_base_id: str, pdf_path: Path):
    with pdf_path.open("rb") as pdf_file:
        return client.post(
            f"/api/knowledge-bases/{knowledge_base_id}/upload",
            files=[
                (
                    "files",
                    (pdf_path.name, pdf_file, "application/pdf"),
                )
            ],
        )


class CaptureStore:
    """Fake Qdrant store that captures ingestion writes without network I/O."""

    init_events: list[dict[str, Any]] = []
    ensure_events: list[dict[str, Any]] = []
    upsert_events: list[dict[str, Any]] = []

    @classmethod
    def reset(cls) -> None:
        cls.init_events = []
        cls.ensure_events = []
        cls.upsert_events = []

    def __init__(
        self,
        url: str,
        api_key: str,
        collection_name: str,
        timeout: float,
        grpc_port: int = 6334,
    ) -> None:
        self._collection_name = collection_name
        self._url = url
        self._timeout = timeout
        self._grpc_port = grpc_port
        type(self).init_events.append(
            {
                "url": url,
                "api_key_present": bool(api_key),
                "collection_name": collection_name,
                "timeout": timeout,
                "grpc_port": grpc_port,
            }
        )

    def ensure_collection(self, vector_size: int) -> None:
        type(self).ensure_events.append(
            {
                "collection_name": self._collection_name,
                "vector_size": vector_size,
            }
        )

    def upsert_documents(self, documents: list[dict[str, Any]], vectors: list[list[float]]) -> None:
        sample_documents: list[dict[str, Any]] = []
        all_source_types: set[str] = set()
        all_structure_types: set[str] = set()
        for document in documents:
            metadata = dict(document.get("metadata") or {})
            source_type = str(metadata.get("source_type") or "")
            structure_type = str(metadata.get("structure_type") or "")
            if source_type:
                all_source_types.add(source_type)
            if structure_type:
                all_structure_types.add(structure_type)

        for document in documents[:3]:
            metadata = dict(document.get("metadata") or {})
            sample_documents.append(
                {
                    "id": str(document.get("id") or ""),
                    "title": str(document.get("title") or ""),
                    "content_length": len(str(document.get("content") or "")),
                    "content_preview": _preview(str(document.get("content") or ""), 500),
                    "source_type": metadata.get("source_type"),
                    "structure_type": metadata.get("structure_type"),
                    "section_title": metadata.get("section_title"),
                    "chunk_index": metadata.get("chunk_index"),
                    "chunk_count": metadata.get("chunk_count"),
                    "relative_path": metadata.get("relative_path"),
                }
            )

        type(self).upsert_events.append(
            {
                "collection_name": self._collection_name,
                "document_count": len(documents),
                "vector_count": len(vectors),
                "vector_dimension": len(vectors[0]) if vectors else 0,
                "all_source_types": sorted(all_source_types),
                "all_structure_types": sorted(all_structure_types),
                "sample_documents": sample_documents,
            }
        )


@contextmanager
def isolated_runtime() -> Iterator[Path]:
    """Isolate runtime settings and file-backed registries to a temp directory."""

    env_keys = {
        "DIFY_EXTERNAL_API_KEY": "",
        "QDRANT_URL": "http://127.0.0.1:65530",
        "QDRANT_API_KEY": "",
        "QWEN_EMBEDDING_MODEL_DIR": str(MODEL_DIR),
    }

    original_env = {key: os.environ.get(key) for key in env_keys}

    with tempfile.TemporaryDirectory(prefix="real-pdf-kb-flow-") as temp_dir:
        temp_root = Path(temp_dir)
        path_env = {
            "KNOWLEDGE_BASE_REGISTRY_PATH": str(temp_root / "knowledge_bases.json"),
            "SESSION_REGISTRY_PATH": str(temp_root / "sessions.json"),
            "CONVERSATION_REGISTRY_PATH": str(temp_root / "conversations.json"),
            "MESSAGE_STORAGE_DIR": str(temp_root / "messages"),
        }
        original_path_env = {key: os.environ.get(key) for key in path_env}

        try:
            for key, value in env_keys.items():
                os.environ[key] = value
            for key, value in path_env.items():
                os.environ[key] = value

            from app.config import get_settings

            get_settings.cache_clear()
            yield temp_root
        finally:
            for key, value in original_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            for key, value in original_path_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

            from app.config import get_settings

            get_settings.cache_clear()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate isolated PDF knowledge-base ingestion without starting real servers.",
    )
    parser.add_argument(
        "--pdf-path",
        default=str(DEFAULT_PDF_PATH),
        help="Target PDF path. Defaults to the first PDF discovered during planning.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    pdf_path = Path(args.pdf_path).expanduser().resolve()
    if not pdf_path.exists() or not pdf_path.is_file():
        print(f"Target PDF not found: {pdf_path}", file=sys.stderr)
        return 2
    if not MODEL_DIR.exists():
        print(f"Local Qwen embedding model not found: {MODEL_DIR}", file=sys.stderr)
        return 2

    output_dir = OUTPUT_ROOT / _safe_stem(pdf_path.stem)
    output_dir.mkdir(parents=True, exist_ok=True)

    with isolated_runtime() as temp_root:
        from fastapi.testclient import TestClient

        from app.config import get_settings
        from app.knowledge_base_service import KnowledgeBaseIngestResult, KnowledgeBaseService
        from app.main import create_app
        from app.pipeline import file_loader as file_loader_module
        from app.pipeline import ingest as ingest_module

        settings = get_settings()
        app = create_app()
        client = TestClient(app)

        stage0 = {
            "test_mode": "in-process FastAPI TestClient",
            "frontend_server_started": False,
            "backend_server_started": False,
            "real_qdrant_used": False,
            "target_pdf": str(pdf_path),
            "pdf_name": pdf_path.name,
            "pdf_size_bytes": pdf_path.stat().st_size,
            "artifact_output_dir": str(output_dir),
            "isolated_registry_path": settings.knowledge_base_registry_path,
            "isolated_message_storage_dir": settings.message_storage_dir,
            "model_dir": settings.qwen_embedding_model_dir,
        }
        _write_json(output_dir / "stage0_environment.json", stage0)
        _print_stage("阶段0-测试环境说明", stage0)

        create_response = client.post(
            "/api/knowledge-bases",
            data={
                "name": "PDF Integration Test KB",
                "description": "Isolated in-process PDF ingestion validation.",
            },
        )
        if create_response.status_code != 200:
            print(create_response.text, file=sys.stderr)
            return 1
        knowledge_base = create_response.json()["item"]
        knowledge_base_id = str(knowledge_base["id"])

        stage1_capture: dict[str, Any] = {}

        def fake_ingest_uploaded_files(
            self: KnowledgeBaseService,
            incoming_knowledge_base_id: str,
            files: list[dict[str, Any]],
        ) -> KnowledgeBaseIngestResult:
            stage1_capture["incoming_knowledge_base_id"] = incoming_knowledge_base_id
            stage1_capture["file_count"] = len(files)
            stage1_capture["file_names"] = [str(file_item.get("name") or "") for file_item in files]
            stage1_capture["content_types"] = [str(file_item.get("content_type") or "") for file_item in files]
            stage1_capture["byte_lengths"] = [
                len(file_item.get("content") or b"")
                for file_item in files
                if isinstance(file_item.get("content"), (bytes, bytearray))
            ]
            kb_item = self.get_knowledge_base(incoming_knowledge_base_id)
            if kb_item is None:
                raise AssertionError("Knowledge base should exist during stage 1 entry test.")
            return KnowledgeBaseIngestResult(
                knowledge_base=kb_item,
                loaded_files=len(files),
                document_count=len(files),
                chunk_count=0,
            )

        with patch.object(KnowledgeBaseService, "ingest_uploaded_files", fake_ingest_uploaded_files):
            entry_response = _upload_pdf(client, knowledge_base_id, pdf_path)

        stage1 = {
            "create_knowledge_base_status": create_response.status_code,
            "knowledge_base_id": knowledge_base_id,
            "knowledge_base_collection": knowledge_base["collection_name"],
            "upload_entry_status": entry_response.status_code,
            "upload_entry_response": entry_response.json(),
            "stage1_service_capture": stage1_capture,
        }
        _write_json(output_dir / "stage1_entry_validation.json", stage1)
        _print_stage("阶段1-文件上传与知识库入库入口可用性", stage1)

        pymupdf4llm = importlib.import_module("pymupdf4llm")
        raw_markdown_output = pymupdf4llm.to_markdown(str(pdf_path), page_chunks=False)
        raw_markdown = raw_markdown_output if isinstance(raw_markdown_output, str) else ""
        extracted_text, extracted_title = file_loader_module.extract_pdf_text(pdf_path)

        stage3 = {
            "pdf_signature_ok": file_loader_module.is_pdf_file(pdf_path),
            "detected_source_type": file_loader_module.detect_source_type(pdf_path),
            "raw_pymupdf4llm_length": len(raw_markdown),
            "raw_pymupdf4llm_preview": _preview(raw_markdown),
            "fallback_used": not raw_markdown.strip() and bool(extracted_text.strip()),
            "final_extracted_title": extracted_title,
            "final_extracted_length": len(extracted_text),
            "final_extracted_preview": _preview(extracted_text),
        }
        _write_text(output_dir / "stage3_raw_pymupdf4llm.md", raw_markdown)
        _write_text(output_dir / "stage3_final_extracted.md", extracted_text)
        _write_json(output_dir / "stage3_processing_summary.json", stage3)
        _print_stage("阶段3-PDF处理后的中间结果", stage3)

        original_extract_pdf_text = file_loader_module.extract_pdf_text
        dispatch_capture: dict[str, Any] = {"calls": []}

        def tracing_extract_pdf_text(file_path: Path) -> tuple[str, str | None]:
            text, title = original_extract_pdf_text(file_path)
            dispatch_capture["calls"].append(
                {
                    "path": str(file_path),
                    "is_pdf_file": file_loader_module.is_pdf_file(file_path),
                    "source_type": file_loader_module.detect_source_type(file_path),
                    "title": title,
                    "text_length": len(text),
                    "text_preview": _preview(text, 300),
                }
            )
            return text, title

        CaptureStore.reset()
        with patch.object(ingest_module, "QdrantStore", CaptureStore), patch.object(
            file_loader_module,
            "extract_pdf_text",
            tracing_extract_pdf_text,
        ):
            full_upload_response = _upload_pdf(client, knowledge_base_id, pdf_path)

        if full_upload_response.status_code != 200:
            print(full_upload_response.text, file=sys.stderr)
            return 1

        full_upload_payload = full_upload_response.json()
        knowledge_base_after = client.get(f"/api/knowledge-bases/{knowledge_base_id}").json()["item"]

        stage2 = {
            "upload_status": full_upload_response.status_code,
            "extract_pdf_text_call_count": len(dispatch_capture["calls"]),
            "dispatch_calls": dispatch_capture["calls"],
            "pdf_module_dispatched": bool(dispatch_capture["calls"]),
        }
        _write_json(output_dir / "stage2_pdf_dispatch.json", stage2)
        _print_stage("阶段2-类型识别与PDF处理模块分发", stage2)

        stage4 = {
            "upload_response": full_upload_payload,
            "knowledge_base_after_upload": knowledge_base_after,
            "qdrant_store_init_events": CaptureStore.init_events,
            "qdrant_store_ensure_events": CaptureStore.ensure_events,
            "qdrant_store_upsert_events": CaptureStore.upsert_events,
            "ingestion_assertions": {
                "loaded_files_is_one": full_upload_payload["loaded_files"] == 1,
                "document_count_is_one": full_upload_payload["document_count"] == 1,
                "chunk_count_positive": int(full_upload_payload["chunk_count"]) > 0,
                "knowledge_base_ready": knowledge_base_after.get("status") == "ready",
                "captured_source_types_all_pdf": CaptureStore.upsert_events
                and CaptureStore.upsert_events[0]["all_source_types"] == ["pdf"],
                "captured_upsert_count_matches_chunk_count": CaptureStore.upsert_events
                and CaptureStore.upsert_events[0]["document_count"] == int(full_upload_payload["chunk_count"]),
            },
        }
        _write_json(output_dir / "stage4_full_ingest.json", stage4)
        if CaptureStore.upsert_events:
            _write_json(
                output_dir / "stage4_upsert_sample_documents.json",
                {"sample_documents": CaptureStore.upsert_events[0]["sample_documents"]},
            )
        _print_stage("阶段4-处理后PDF文档的完整知识库入库流程", stage4)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
