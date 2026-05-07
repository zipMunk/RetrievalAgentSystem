"""Helpers for loading local text and markdown files into ingestible documents."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable
from uuid import NAMESPACE_URL, uuid5

from app.pipeline.chunking import build_chunked_documents


SUPPORTED_EXTENSIONS = {".md", ".txt"}


def discover_supported_files(input_paths: Iterable[str | Path]) -> list[Path]:
    """Collect supported text files from files or directories."""

    discovered: dict[Path, Path] = {}
    for raw_path in input_paths:
        path = Path(raw_path).expanduser().resolve()
        if not path.exists():
            continue

        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            discovered[path] = path
            continue

        if path.is_dir():
            for child in sorted(path.rglob("*")):
                if child.is_file() and child.suffix.lower() in SUPPORTED_EXTENSIONS:
                    discovered[child.resolve()] = child.resolve()

    return sorted(discovered.values())


def extract_title(file_path: Path, content: str) -> str:
    """Extract a human-friendly title from file content or file name."""

    if file_path.suffix.lower() == ".md":
        match = re.search(r"^#\s+(.+?)\s*$", content, flags=re.MULTILINE)
        if match:
            return match.group(1).strip()
    return file_path.stem.replace("_", " ").replace("-", " ").strip() or file_path.name


def build_documents_from_files(
    file_paths: Iterable[Path],
    base_dir: str | Path | None = None,
    *,
    model_dir: str | Path | None = None,
    chunk_target_tokens: int = 384,
    chunk_max_tokens: int = 512,
    chunk_overlap_tokens: int = 64,
) -> list[dict[str, object]]:
    """Convert local files into ingest pipeline document payloads."""

    resolved_base_dir = Path(base_dir).resolve() if base_dir else None
    documents: list[dict[str, object]] = []
    for file_path in file_paths:
        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            continue

        relative_path = (
            str(file_path.resolve().relative_to(resolved_base_dir))
            if resolved_base_dir and file_path.resolve().is_relative_to(resolved_base_dir)
            else file_path.name
        )
        source_doc_id = str(uuid5(NAMESPACE_URL, file_path.resolve().as_uri()))
        title = extract_title(file_path, content)
        if model_dir:
            chunked_documents = build_chunked_documents(
                file_path=file_path,
                title=title,
                content=content,
                source_doc_id=source_doc_id,
                model_dir=model_dir,
                chunk_target_tokens=chunk_target_tokens,
                chunk_max_tokens=chunk_max_tokens,
                chunk_overlap_tokens=chunk_overlap_tokens,
            )
            for chunk in chunked_documents:
                chunk["metadata"].update(
                    {
                        "file_name": file_path.name,
                        "relative_path": relative_path,
                        "source_path": str(file_path.resolve()),
                        "source_type": "markdown" if file_path.suffix.lower() == ".md" else "text",
                    }
                )
            documents.extend(chunked_documents)
            continue

        documents.append(
            {
                "id": source_doc_id,
                "title": title,
                "content": content,
                "metadata": {
                    "file_name": file_path.name,
                    "relative_path": relative_path,
                    "source_path": str(file_path.resolve()),
                    "source_type": "markdown" if file_path.suffix.lower() == ".md" else "text",
                },
            }
        )

    return documents
