# Step 1 - Understand Intent

## Functional Requirements

### FR-1: Local embedding ingestion pipeline
Build a local pipeline that takes plain text documents, generates embeddings with the downloaded `Qwen/Qwen3-Embedding-0.6B` model, creates a Qdrant collection if needed, and upserts those documents with payload metadata.

### FR-2: Qdrant-backed retrieval endpoint
Make the existing `POST /api/retrieval` endpoint use vector search against Qdrant when the configured collection contains embedded documents, while preserving the existing fallback behavior when Qdrant is unavailable or empty.

## Assumptions

- Qdrant runs locally on `http://localhost:6333` and can be used as a disposable local test target.
- The downloaded embedding model directory under `Backend/models/Qwen3-Embedding-0.6B` is the source of truth for local embedding inference.
- A minimal local MVP can use the same embedding function for both document and query text without adding separate instruction prompts.
