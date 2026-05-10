"""Helpers for loading local text, markdown, and PDF files into ingestible documents."""

from __future__ import annotations

import importlib
import re
from pathlib import Path
from typing import Callable, Iterable
from uuid import NAMESPACE_URL, uuid5

from app.pipeline.chunking import build_chunked_documents


_PDF_SIGNATURE = b"%PDF-"
SUPPORTED_EXTENSIONS = {".md", ".txt", ".pdf"}
ProgressCallback = Callable[[str, str], None]


def discover_supported_files(input_paths: Iterable[str | Path]) -> list[Path]:
    """Collect supported source files from files or directories."""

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


def detect_source_type(file_path: Path) -> str:
    """Map a file suffix to the normalized source type label."""

    suffix = file_path.suffix.lower()
    if suffix == ".md":
        return "markdown"
    if suffix == ".pdf":
        return "pdf"
    return "text"


def is_pdf_file(file_path: Path) -> bool:
    """Return whether a file starts with the standard PDF header signature."""

    with file_path.open("rb") as file:
        return file.read(len(_PDF_SIGNATURE)) == _PDF_SIGNATURE


def extract_title(file_path: Path, content: str, *, pdf_title: str | None = None) -> str:
    """Extract a human-friendly title from file content or file name."""

    if pdf_title:
        return pdf_title
    if file_path.suffix.lower() == ".md":
        match = re.search(r"^#\s+(.+?)\s*$", content, flags=re.MULTILINE)
        if match:
            return match.group(1).strip()
    return file_path.stem.replace("_", " ").replace("-", " ").strip() or file_path.name


def extract_pdf_text(file_path: Path) -> tuple[str, str | None]:
    """Extract PDF content with PyMuPDF4LLM and fall back to PyMuPDF text when needed."""

    if not is_pdf_file(file_path):
        raise ValueError(f"{file_path.name} is not a valid PDF file.")

    fitz = importlib.import_module("fitz")
    pymupdf4llm = importlib.import_module("pymupdf4llm")

    doc = fitz.open(str(file_path))
    try:
        metadata = doc.metadata or {}
        title = str(metadata.get("title") or "").strip() or None
        markdown_output = pymupdf4llm.to_markdown(str(file_path), page_chunks=False)
        markdown_content = markdown_output.strip() if isinstance(markdown_output, str) else ""
        if markdown_content:
            return markdown_content, title

        parts: list[str] = []
        for index, page in enumerate(doc, start=1):
            page_text = page.get_text().strip()
            if not page_text:
                continue
            parts.append(f"## Page {index}\n\n{page_text}")

        return "\n\n".join(parts), title
    finally:
        doc.close()


def build_documents_from_files(
    file_paths: Iterable[Path],
    base_dir: str | Path | None = None,
    *,
    model_dir: str | Path | None = None,
    chunk_target_tokens: int = 384,
    chunk_max_tokens: int = 512,
    chunk_overlap_tokens: int = 64,
    progress: ProgressCallback | None = None,
) -> list[dict[str, object]]:
    """Convert local files into ingest pipeline document payloads."""

    resolved_base_dir = Path(base_dir).resolve() if base_dir else None
    documents: list[dict[str, object]] = []
    for file_path in file_paths:
        suffix = file_path.suffix.lower()
        pdf_title: str | None = None
        try:
            if progress:
                progress("parsing", f"正在解析文档：{file_path.name}")
            if suffix == ".pdf":
                content, pdf_title = extract_pdf_text(file_path)
            else:
                content = file_path.read_text(encoding="utf-8")
        except (ImportError, OSError, RuntimeError, UnicodeError, ValueError):
            continue

        content = content.strip()
        if not content:
            continue

        relative_path = (
            str(file_path.resolve().relative_to(resolved_base_dir))
            if resolved_base_dir and file_path.resolve().is_relative_to(resolved_base_dir)
            else file_path.name
        )
        source_doc_id = str(uuid5(NAMESPACE_URL, file_path.resolve().as_uri()))
        title = extract_title(file_path, content, pdf_title=pdf_title)
        source_type = detect_source_type(file_path)
        if model_dir:
            if progress:
                progress("chunking", f"正在切分文档：{file_path.name}")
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
                        "source_type": source_type,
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
                    "source_type": source_type,
                },
            }
        )

    return documents
