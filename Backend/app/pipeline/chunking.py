"""Structure-aware, semantic-aware, and token-aware chunking utilities."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from app.embedding.qwen import get_local_qwen_embedder, get_local_qwen_tokenizer


_SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[。！？.!?])\s+")


@dataclass(frozen=True)
class StructuralSection:
    """A structure-preserving section extracted from a source document."""

    section_title: str
    section_path: tuple[str, ...]
    structure_type: str
    content: str


@dataclass(frozen=True)
class SemanticUnit:
    """A local semantic unit used as the smallest mergeable chunk input."""

    text: str
    token_count: int
    continuity_prev: float | None


@dataclass(frozen=True)
class ChunkingConfig:
    """Chunking parameters shared across the chunking pipeline."""

    target_tokens: int = 384
    max_tokens: int = 512
    overlap_tokens: int = 64

    def __post_init__(self) -> None:
        if self.target_tokens <= 0:
            raise ValueError("chunk_target_tokens must be greater than 0")
        if self.max_tokens <= 0:
            raise ValueError("chunk_max_tokens must be greater than 0")
        if self.target_tokens > self.max_tokens:
            raise ValueError("chunk_target_tokens cannot exceed chunk_max_tokens")
        if self.overlap_tokens < 0 or self.overlap_tokens >= self.max_tokens:
            raise ValueError("chunk_overlap_tokens must be between 0 and chunk_max_tokens - 1")


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    return float(sum(a * b for a, b in zip(left, right, strict=True)))


def _split_markdown_sections(content: str, fallback_title: str) -> list[StructuralSection]:
    sections: list[StructuralSection] = []
    current_lines: list[str] = []
    current_path: list[str] = [fallback_title]

    def flush() -> None:
        text = "\n".join(current_lines).strip()
        if not text:
            current_lines.clear()
            return
        sections.append(
            StructuralSection(
                section_title=current_path[-1] if current_path else fallback_title,
                section_path=tuple(current_path),
                structure_type="markdown",
                content=text,
            )
        )
        current_lines.clear()

    for line in content.splitlines():
        match = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if match:
            flush()
            level = len(match.group(1))
            title = match.group(2).strip()
            if level == 1:
                current_path = [title]
            else:
                current_path = current_path[: level - 1] + [title]
            continue
        current_lines.append(line)

    flush()
    return sections or [
        StructuralSection(
            section_title=fallback_title,
            section_path=(fallback_title,),
            structure_type="markdown",
            content=content.strip(),
        )
    ]


def _split_text_sections(content: str, fallback_title: str) -> list[StructuralSection]:
    paragraphs = [paragraph.strip() for paragraph in re.split(r"\n\s*\n", content) if paragraph.strip()]
    if not paragraphs:
        return []

    return [
        StructuralSection(
            section_title=fallback_title,
            section_path=(fallback_title,),
            structure_type="text",
            content=paragraph,
        )
        for paragraph in paragraphs
    ]


def _split_pdf_sections(content: str, fallback_title: str) -> list[StructuralSection]:
    """Split PDF-derived markdown into sections while preserving PDF source type."""

    markdown_sections = _split_markdown_sections(content, fallback_title)
    return [
        StructuralSection(
            section_title=section.section_title,
            section_path=section.section_path,
            structure_type="pdf",
            content=section.content,
        )
        for section in markdown_sections
    ]


def _split_section_blocks(section: StructuralSection) -> list[str]:
    blocks = [block.strip() for block in re.split(r"\n\s*\n", section.content) if block.strip()]
    return blocks or [section.content.strip()]


def _split_block_to_units(tokenizer, text: str, max_tokens: int) -> list[str]:
    token_count = len(tokenizer.encode(text, add_special_tokens=False))
    if token_count <= max_tokens:
        return [text.strip()]

    sentence_candidates = [segment.strip() for segment in _SENTENCE_SPLIT_PATTERN.split(text) if segment.strip()]
    if len(sentence_candidates) <= 1:
        tokens = tokenizer.encode(text, add_special_tokens=False)
        return [
            tokenizer.decode(tokens[index : index + max_tokens], skip_special_tokens=True).strip()
            for index in range(0, len(tokens), max_tokens)
            if tokenizer.decode(tokens[index : index + max_tokens], skip_special_tokens=True).strip()
        ]

    units: list[str] = []
    current_parts: list[str] = []
    current_tokens = 0
    for sentence in sentence_candidates:
        sentence_tokens = len(tokenizer.encode(sentence, add_special_tokens=False))
        if sentence_tokens > max_tokens:
            if current_parts:
                units.append(" ".join(current_parts).strip())
                current_parts = []
                current_tokens = 0
            units.extend(_split_block_to_units(tokenizer, sentence, max_tokens))
            continue

        if current_parts and current_tokens + sentence_tokens > max_tokens:
            units.append(" ".join(current_parts).strip())
            current_parts = [sentence]
            current_tokens = sentence_tokens
            continue

        current_parts.append(sentence)
        current_tokens += sentence_tokens

    if current_parts:
        units.append(" ".join(current_parts).strip())
    return units


def _build_semantic_units_for_section(
    *,
    section: StructuralSection,
    source_title: str,
    tokenizer,
    embedder,
    config: ChunkingConfig,
) -> list[SemanticUnit]:
    section_title = section.section_title or source_title
    prefix_text = f"{section_title}\n\n" if section_title and section_title != source_title else ""
    prefix_token_count = len(tokenizer.encode(prefix_text, add_special_tokens=False))
    body_target_tokens = max(config.target_tokens - prefix_token_count, 1)
    block_texts = _split_section_blocks(section)
    unit_texts: list[str] = []
    for block in block_texts:
        unit_texts.extend(_split_block_to_units(tokenizer, block, body_target_tokens))

    if not unit_texts:
        return []

    embeddings = embedder.encode(unit_texts) if len(unit_texts) > 1 else None
    units: list[SemanticUnit] = []
    for index, text in enumerate(unit_texts):
        continuity_prev = None
        if embeddings and index > 0:
            continuity_prev = _cosine_similarity(embeddings[index - 1], embeddings[index])
        units.append(
            SemanticUnit(
                text=text,
                token_count=len(tokenizer.encode(text, add_special_tokens=False)),
                continuity_prev=continuity_prev,
            )
        )
    return units


def _build_overlap_start_index(units: list[SemanticUnit], overlap_tokens: int) -> int:
    if overlap_tokens <= 0 or len(units) <= 1:
        return len(units)

    collected = 0
    start_index = len(units)
    for index in range(len(units) - 1, 0, -1):
        candidate_tokens = collected + units[index].token_count
        if candidate_tokens > overlap_tokens:
            break
        collected = candidate_tokens
        start_index = index
    return start_index


def _assemble_chunks_for_section(
    *,
    source_doc_id: str,
    source_title: str,
    section: StructuralSection,
    units: list[SemanticUnit],
    tokenizer,
    config: ChunkingConfig,
) -> list[dict[str, Any]]:
    if not units:
        return []

    section_title = section.section_title or source_title
    section_path = list(section.section_path or (section_title,))
    prefix_text = f"{section_title}\n\n" if section_title and section_title != source_title else ""
    prefix_token_count = len(tokenizer.encode(prefix_text, add_special_tokens=False))

    chunks: list[dict[str, Any]] = []
    index = 0
    while index < len(units):
        current_units: list[SemanticUnit] = []
        content_tokens = 0
        cursor = index
        while cursor < len(units):
            candidate_tokens = prefix_token_count + content_tokens + units[cursor].token_count
            if current_units and candidate_tokens > config.max_tokens:
                break
            if not current_units:
                current_units.append(units[cursor])
                content_tokens += units[cursor].token_count
                cursor += 1
                continue
            if prefix_token_count + content_tokens < config.target_tokens:
                current_units.append(units[cursor])
                content_tokens += units[cursor].token_count
                cursor += 1
                continue
            continuity = units[cursor].continuity_prev
            if continuity is not None and continuity >= 0.82 and candidate_tokens <= config.max_tokens:
                current_units.append(units[cursor])
                content_tokens += units[cursor].token_count
                cursor += 1
                continue
            break

        body_text = "\n\n".join(unit.text for unit in current_units).strip()
        chunk_content = f"{prefix_text}{body_text}".strip()
        chunk_tokens = prefix_token_count + content_tokens
        chunks.append(
            {
                "id": "",
                "title": section_title or source_title,
                "content": chunk_content,
                "metadata": {
                    "source_doc_id": source_doc_id,
                    "section_title": section_title,
                    "section_path": section_path,
                    "structure_type": section.structure_type,
                    "chunk_token_count": chunk_tokens,
                    "chunk_token_start": sum(unit.token_count for unit in units[:index]),
                    "chunk_token_end": sum(unit.token_count for unit in units[:cursor]),
                },
            }
        )

        if cursor >= len(units):
            break

        overlap_index = _build_overlap_start_index(current_units, config.overlap_tokens)
        index = max(index + 1, index + overlap_index)

    return chunks


def _attach_chunk_continuity(chunked_documents: list[dict[str, Any]], embedder) -> None:
    if len(chunked_documents) <= 1:
        if chunked_documents:
            metadata = chunked_documents[0]["metadata"]
            metadata["continuity_score_prev"] = None
            metadata["continuity_score_next"] = None
        return

    embeddings = embedder.encode([str(document["content"]) for document in chunked_documents])
    for index, document in enumerate(chunked_documents):
        metadata = document["metadata"]
        metadata["continuity_score_prev"] = (
            _cosine_similarity(embeddings[index - 1], embeddings[index]) if index > 0 else None
        )
        metadata["continuity_score_next"] = (
            _cosine_similarity(embeddings[index], embeddings[index + 1])
            if index + 1 < len(embeddings)
            else None
        )


def build_chunked_documents(
    *,
    file_path: Path,
    title: str,
    content: str,
    source_doc_id: str,
    model_dir: str | Path,
    chunk_target_tokens: int,
    chunk_max_tokens: int,
    chunk_overlap_tokens: int,
) -> list[dict[str, Any]]:
    """Split a document by structure, semantic continuity, and token windows."""

    effective_target_tokens = min(chunk_target_tokens, chunk_max_tokens)
    config = ChunkingConfig(
        target_tokens=effective_target_tokens,
        max_tokens=chunk_max_tokens,
        overlap_tokens=chunk_overlap_tokens,
    )
    tokenizer = get_local_qwen_tokenizer(str(model_dir))
    embedder = get_local_qwen_embedder(str(model_dir))
    suffix = file_path.suffix.lower()
    sections = (
        _split_markdown_sections(content, title)
        if suffix == ".md"
        else _split_pdf_sections(content, title)
        if suffix == ".pdf"
        else _split_text_sections(content, title)
    )

    chunked_documents: list[dict[str, Any]] = []
    for section in sections:
        units = _build_semantic_units_for_section(
            section=section,
            source_title=title,
            tokenizer=tokenizer,
            embedder=embedder,
            config=config,
        )
        chunked_documents.extend(
            _assemble_chunks_for_section(
                source_doc_id=source_doc_id,
                source_title=title,
                section=section,
                units=units,
                tokenizer=tokenizer,
                config=config,
            )
        )

    total_chunks = len(chunked_documents)
    for index, document in enumerate(chunked_documents):
        document["id"] = str(uuid5(NAMESPACE_URL, f"{source_doc_id}::chunk::{index}"))
        document["metadata"]["chunk_index"] = index
        document["metadata"]["chunk_count"] = total_chunks
    _attach_chunk_continuity(chunked_documents, embedder)
    return chunked_documents
