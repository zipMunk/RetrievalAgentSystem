"""Post-retrieval adjacent chunk expansion logic."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from typing import TypedDict


@dataclass(frozen=True)
class AdjacentExpansionConfig:
    """Configuration for retrieval-time adjacent chunk expansion."""

    continuity_threshold: float = 0.8
    max_adjacent_chunks: int = 1


class _WindowBucket(TypedDict):
    anchor_record: dict[str, Any]
    expanded_indices: list[int]


def _to_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _planned_indices(anchor_metadata: dict[str, Any], config: AdjacentExpansionConfig) -> list[int]:
    chunk_index = _to_int(anchor_metadata.get("chunk_index"))
    chunk_count = _to_int(anchor_metadata.get("chunk_count"))
    if chunk_index is None or chunk_count is None:
        return []

    planned = {chunk_index}
    prev_index = chunk_index
    next_index = chunk_index
    prev_score = _to_float(anchor_metadata.get("continuity_score_prev"))
    next_score = _to_float(anchor_metadata.get("continuity_score_next"))

    if prev_score is not None and prev_score >= config.continuity_threshold:
        for _ in range(config.max_adjacent_chunks):
            prev_index -= 1
            if prev_index < 0:
                break
            planned.add(prev_index)

    if next_score is not None and next_score >= config.continuity_threshold:
        for _ in range(config.max_adjacent_chunks):
            next_index += 1
            if next_index >= chunk_count:
                break
            planned.add(next_index)

    return sorted(planned)


def _merge_record(
    *,
    anchor_record: dict[str, Any],
    ordered_records: list[dict[str, Any]],
    expanded_indices: list[int],
) -> dict[str, Any]:
    merged_content = "\n\n".join(record["content"] for record in ordered_records)
    metadata = dict(anchor_record.get("metadata", {}))
    metadata["context_expanded"] = len(expanded_indices) > 1
    metadata["expanded_chunk_indices"] = expanded_indices
    metadata["anchor_chunk_index"] = metadata.get("chunk_index")
    return {
        "content": merged_content,
        "title": anchor_record["title"],
        "score": anchor_record["score"],
        "metadata": metadata,
    }


def expand_adjacent_records(
    *,
    seed_records: list[dict[str, Any]],
    source_chunk_lookup: dict[str, dict[int, dict[str, Any]]],
    config: AdjacentExpansionConfig,
) -> list[dict[str, Any]]:
    """Expand seed records with adjacent chunks when continuity is strong."""

    window_buckets: dict[str, list[_WindowBucket]] = {}

    def _is_overlapping(left: list[int], right: list[int]) -> bool:
        return bool(set(left).intersection(right))

    def _merge_indices(left: list[int], right: list[int]) -> list[int]:
        return sorted(set(left).union(right))

    for seed_record in seed_records:
        metadata = dict(seed_record.get("metadata", {}))
        source_doc_id = str(metadata.get("source_doc_id") or "").strip()
        if not source_doc_id:
            anchor_index = _to_int(metadata.get("chunk_index"))
            seed_indices = [anchor_index] if anchor_index is not None else []
            source_doc_id = f"__seed__::{len(window_buckets)}"
            window_buckets[source_doc_id] = [
                {
                    "anchor_record": {**seed_record, "metadata": metadata},
                    "expanded_indices": seed_indices,
                }
            ]
            continue

        expanded_indices = _planned_indices(metadata, config)
        if not expanded_indices:
            anchor_index = _to_int(metadata.get("chunk_index"))
            expanded_indices = [anchor_index] if anchor_index is not None else []

        buckets = window_buckets.setdefault(source_doc_id, [])
        overlapping_positions = [
            index
            for index, bucket in enumerate(buckets)
            if _is_overlapping(bucket["expanded_indices"], expanded_indices)
        ]
        if overlapping_positions:
            anchors = [buckets[position]["anchor_record"] for position in overlapping_positions]
            merged_indices = list(expanded_indices)
            for position in overlapping_positions:
                merged_indices = _merge_indices(merged_indices, buckets[position]["expanded_indices"])

            for position in reversed(overlapping_positions):
                buckets.pop(position)

            buckets.append(
                {
                    "anchor_record": anchors[0] if anchors else seed_record,
                    "expanded_indices": merged_indices,
                }
            )
            continue

        buckets.append(
            {
                "anchor_record": seed_record,
                "expanded_indices": expanded_indices,
            }
        )

    expanded_records: list[dict[str, Any]] = []
    for source_doc_id, buckets in window_buckets.items():
        chunk_lookup = source_chunk_lookup.get(source_doc_id, {})
        for bucket in buckets:
            anchor_record = bucket["anchor_record"]
            expanded_indices = bucket["expanded_indices"]
            ordered_records = [chunk_lookup[index] for index in expanded_indices if index in chunk_lookup]
            if not ordered_records:
                metadata = dict(anchor_record.get("metadata", {}))
                metadata["context_expanded"] = False
                metadata["expanded_chunk_indices"] = (
                    [metadata.get("chunk_index")] if metadata.get("chunk_index") is not None else []
                )
                metadata["anchor_chunk_index"] = metadata.get("chunk_index")
                expanded_records.append({**anchor_record, "metadata": metadata})
                continue

            expanded_records.append(
                _merge_record(
                    anchor_record=anchor_record,
                    ordered_records=ordered_records,
                    expanded_indices=expanded_indices,
                )
            )

    return expanded_records
