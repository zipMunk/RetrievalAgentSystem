"""Manual CLI for ingesting external A/B sources into Qdrant."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings
from app.pipeline.ingest import ingest_documents
from app.pipeline.source_adapters import load_open_docs_from_urls, load_openalex_works


def _load_urls_from_file(file_path: str | None) -> list[str]:
    if not file_path:
        return []

    path = Path(file_path).expanduser().resolve()
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"URL file not found: {path}")

    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _metadata_source_type(document: dict[str, object]) -> str:
    metadata = document.get("metadata")
    if isinstance(metadata, dict):
        source_type = metadata.get("source_type")
        if isinstance(source_type, str):
            return source_type
    return ""


def build_parser() -> argparse.ArgumentParser:
    """Build CLI parser for external source ingestion."""

    settings = get_settings()
    parser = argparse.ArgumentParser(
        description="Ingest external A(open docs) and B(OpenAlex) sources into a Qdrant collection.",
    )

    parser.add_argument(
        "--source-mode",
        choices=["a", "b", "ab"],
        default="ab",
        help="A=open docs URL, B=OpenAlex. AB ingests both.",
    )
    parser.add_argument(
        "--open-doc-url",
        action="append",
        default=[],
        help="A source URL. Repeat this argument to pass multiple URLs.",
    )
    parser.add_argument(
        "--open-doc-urls-file",
        default="",
        help="Path to a text file containing open-doc URLs, one per line.",
    )
    parser.add_argument(
        "--openalex-query",
        default="",
        help="B source query used to fetch papers from OpenAlex.",
    )
    parser.add_argument(
        "--openalex-max-results",
        type=int,
        default=20,
        help="Maximum OpenAlex works to fetch (per request up to 50).",
    )
    parser.add_argument(
        "--source-timeout",
        type=float,
        default=20.0,
        help="HTTP timeout in seconds for external source loading.",
    )
    parser.add_argument(
        "--max-content-chars",
        type=int,
        default=20000,
        help="Maximum characters retained for each open-doc page.",
    )

    parser.add_argument(
        "--collection",
        default=settings.qdrant_collection_name,
        help="Target Qdrant collection name. Defaults to configured collection.",
    )
    parser.add_argument(
        "--qdrant-url",
        default=settings.qdrant_url,
        help="Qdrant HTTP URL.",
    )
    parser.add_argument(
        "--grpc-port",
        type=int,
        default=settings.qdrant_grpc_port,
        help="Qdrant gRPC port.",
    )
    parser.add_argument(
        "--model-dir",
        default=settings.qwen_embedding_model_dir,
        help="Local Qwen embedding model directory.",
    )
    parser.add_argument(
        "--max-length",
        type=int,
        default=settings.qwen_embedding_max_length,
        help="Tokenizer max length.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Load source documents and print plan without writing to Qdrant.",
    )
    return parser


def main() -> int:
    """Execute external source ingestion workflow."""

    parser = build_parser()
    args = parser.parse_args()
    settings = get_settings()

    external_documents: list[dict[str, object]] = []

    if args.source_mode in {"a", "ab"}:
        urls = [url.strip() for url in args.open_doc_url if url.strip()]
        urls.extend(_load_urls_from_file(args.open_doc_urls_file))
        unique_urls = list(dict.fromkeys(urls))
        if unique_urls:
            external_documents.extend(
                load_open_docs_from_urls(
                    unique_urls,
                    timeout=args.source_timeout,
                    max_content_chars=args.max_content_chars,
                )
            )

    if args.source_mode in {"b", "ab"}:
        if args.openalex_query.strip():
            external_documents.extend(
                load_openalex_works(
                    query=args.openalex_query.strip(),
                    max_results=args.openalex_max_results,
                    timeout=args.source_timeout,
                )
            )

    if not external_documents:
        print(
            "No external documents loaded. Check source arguments: --open-doc-url/--open-doc-urls-file/--openalex-query.",
            file=sys.stderr,
        )
        return 2

    payload = {
        "collection_name": args.collection,
        "source_mode": args.source_mode,
        "document_count": len(external_documents),
        "dry_run": bool(args.dry_run),
        "sources": {
            "open_doc_urls": len(
                [doc for doc in external_documents if _metadata_source_type(doc) == "open-doc-url"]
            ),
            "openalex_works": len(
                [doc for doc in external_documents if _metadata_source_type(doc) == "openalex"]
            ),
        },
        "sample_titles": [str(doc.get("title", "")) for doc in external_documents[:5]],
    }

    if args.dry_run:
        print(json.dumps(payload, ensure_ascii=False))
        return 0

    ingested_count = ingest_documents(
        documents=external_documents,
        collection_name=args.collection,
        qdrant_url=args.qdrant_url,
        model_dir=args.model_dir,
        timeout=settings.qdrant_timeout,
        vector_size=settings.qdrant_vector_size,
        max_length=args.max_length,
        grpc_port=args.grpc_port,
    )
    payload["ingested_count"] = ingested_count
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
