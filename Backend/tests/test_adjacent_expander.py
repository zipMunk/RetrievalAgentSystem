"""Unit tests for adjacent chunk expansion merge behavior."""

from __future__ import annotations

from app.retrieval.adjacent_expander import AdjacentExpansionConfig, expand_adjacent_records


def test_expand_adjacent_records_merges_overlapping_windows() -> None:
    """Overlapping windows from the same source should merge into one expanded record."""

    seed_records = [
        {
            "content": "Chunk 1",
            "title": "Chunk 1",
            "score": 0.91,
            "metadata": {
                "source_doc_id": "doc-1",
                "chunk_index": 1,
                "chunk_count": 4,
                "continuity_score_prev": 0.95,
                "continuity_score_next": 0.94,
            },
        },
        {
            "content": "Chunk 2",
            "title": "Chunk 2",
            "score": 0.83,
            "metadata": {
                "source_doc_id": "doc-1",
                "chunk_index": 2,
                "chunk_count": 4,
                "continuity_score_prev": 0.94,
                "continuity_score_next": 0.92,
            },
        },
    ]
    source_chunk_lookup = {
        "doc-1": {
            0: {"content": "Chunk 0", "title": "Chunk 0", "score": 0.0, "metadata": {"chunk_index": 0}},
            1: {"content": "Chunk 1", "title": "Chunk 1", "score": 0.0, "metadata": {"chunk_index": 1}},
            2: {"content": "Chunk 2", "title": "Chunk 2", "score": 0.0, "metadata": {"chunk_index": 2}},
            3: {"content": "Chunk 3", "title": "Chunk 3", "score": 0.0, "metadata": {"chunk_index": 3}},
        }
    }

    expanded = expand_adjacent_records(
        seed_records=seed_records,
        source_chunk_lookup=source_chunk_lookup,
        config=AdjacentExpansionConfig(continuity_threshold=0.8, max_adjacent_chunks=1),
    )

    assert len(expanded) == 1
    assert expanded[0]["content"] == "Chunk 0\n\nChunk 1\n\nChunk 2\n\nChunk 3"
    assert expanded[0]["metadata"]["expanded_chunk_indices"] == [0, 1, 2, 3]
    assert expanded[0]["metadata"]["anchor_chunk_index"] == 1
    assert expanded[0]["metadata"]["context_expanded"] is True
