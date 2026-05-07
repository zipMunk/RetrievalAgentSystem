"""Reciprocal Rank Fusion (RRF) utilities for multi-route retrieval."""

from __future__ import annotations

from typing import Any


def _record_key(record: dict[str, Any]) -> str:
    metadata = record.get("metadata") or {}
    source_doc_id = str(metadata.get("source_doc_id") or "").strip()
    chunk_index = metadata.get("chunk_index")
    title = str(record.get("title") or "").strip()
    content = str(record.get("content") or "").strip()

    if source_doc_id and chunk_index is not None:
        return f"{source_doc_id}::{chunk_index}"
    if source_doc_id:
        return source_doc_id
    if title and content:
        return f"{title}::{hash(content)}"
    return str(hash(content))


def rrf_fuse(
    ranked_routes: list[list[dict[str, Any]]],
    *,
    top_k: int,
    rrf_k: int = 60,
) -> list[dict[str, Any]]:
    """Fuse multiple ranked result lists with Reciprocal Rank Fusion."""

    fused_scores: dict[str, float] = {}
    record_map: dict[str, dict[str, Any]] = {}

    for route_index, records in enumerate(ranked_routes):
        for rank, record in enumerate(records, start=1):
            key = _record_key(record)
            fused_scores[key] = fused_scores.get(key, 0.0) + (1.0 / (rrf_k + rank))

            if key not in record_map:
                metadata = dict(record.get("metadata") or {})
                metadata.setdefault("retrieval_routes", [])
                record_map[key] = {
                    "content": record.get("content", ""),
                    "title": record.get("title", "Untitled"),
                    "score": float(record.get("score", 0.0)),
                    "metadata": metadata,
                }

            route_tags = record_map[key]["metadata"].setdefault("retrieval_routes", [])
            route_name = f"route_{route_index + 1}"
            if route_name not in route_tags:
                route_tags.append(route_name)

    ranked = sorted(fused_scores.items(), key=lambda item: item[1], reverse=True)
    fused_records: list[dict[str, Any]] = []
    for key, fused_score in ranked[:top_k]:
        record = dict(record_map[key])
        metadata = dict(record.get("metadata") or {})
        metadata["rrf_score"] = fused_score
        record["metadata"] = metadata
        record["score"] = float(fused_score)
        fused_records.append(record)

    return fused_records
