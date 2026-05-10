"""Manual CLI for ingesting local markdown, text, and PDF files into Qdrant."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings
from app.pipeline.file_loader import build_documents_from_files, discover_supported_files
from app.pipeline.ingest import ingest_documents


def build_parser() -> argparse.ArgumentParser:
    """Build CLI parser for local document ingestion."""

    settings = get_settings()
    parser = argparse.ArgumentParser(
        description="Read local .md/.txt/.pdf files and batch ingest them into a Qdrant collection.",
    )
    parser.add_argument("paths", nargs="+", help="One or more files or directories to ingest.")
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
        "--chunk-target-tokens",
        type=int,
        default=settings.chunk_target_tokens,
        help="Preferred token target used before hard-max chunk splitting.",
    )
    parser.add_argument(
        "--chunk-max-tokens",
        type=int,
        default=settings.chunk_max_tokens,
        help="Maximum token count per chunk before embedding.",
    )
    parser.add_argument(
        "--chunk-overlap-tokens",
        type=int,
        default=settings.chunk_overlap_tokens,
        help="Token overlap preserved between adjacent chunks.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only scan files and print the ingestion plan without writing to Qdrant.",
    )
    return parser


def main() -> int:
    """Execute local file ingestion workflow."""

    parser = build_parser()
    args = parser.parse_args()

    file_paths = discover_supported_files(args.paths)
    if not file_paths:
        print("No supported .md, .txt, or .pdf files found.", file=sys.stderr)
        return 2

    effective_chunk_target_tokens = min(args.chunk_target_tokens, args.chunk_max_tokens)
    common_base = Path(os.path.commonpath([str(path.parent) for path in file_paths]))

    documents = build_documents_from_files(
        file_paths,
        base_dir=common_base,
        model_dir=args.model_dir,
        chunk_target_tokens=effective_chunk_target_tokens,
        chunk_max_tokens=args.chunk_max_tokens,
        chunk_overlap_tokens=args.chunk_overlap_tokens,
    )
    if not documents:
        print("Supported files were found, but all were empty after trimming.", file=sys.stderr)
        return 2

    payload = {
        "collection_name": args.collection,
        "file_count": len(file_paths),
        "chunk_count": len(documents),
        "chunk_target_tokens": effective_chunk_target_tokens,
        "chunk_max_tokens": args.chunk_max_tokens,
        "chunk_overlap_tokens": args.chunk_overlap_tokens,
        "ingested_count": len(documents),
        "files": [str(path) for path in file_paths],
        "dry_run": bool(args.dry_run),
    }

    if args.dry_run:
        print(json.dumps(payload, ensure_ascii=False))
        return 0

    ingested_count = ingest_documents(
        documents=documents,
        collection_name=args.collection,
        qdrant_url=args.qdrant_url,
        model_dir=args.model_dir,
        timeout=get_settings().qdrant_timeout,
        vector_size=get_settings().qdrant_vector_size,
        max_length=args.max_length,
        grpc_port=args.grpc_port,
    )
    payload["ingested_count"] = ingested_count
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
