# Step 1 - Understand Intent

## Functional Requirements

### FR-1: Manual filesystem ingestion
Provide a manually executable script that accepts one or more local paths, recursively reads `.md` and `.txt` files, and transforms them into document records for ingestion.

### FR-2: Batch write into configured Qdrant collection
The script must reuse the local Qwen embedding pipeline and Qdrant ingestion pipeline to batch write document vectors and metadata into the configured collection, defaulting to `documents`.

## Assumptions

- Supported file types for the first iteration are limited to `.md` and `.txt`.
- Markdown files may use the first level-one heading as title; otherwise the file stem is acceptable.
- The script may support overriding the target collection for safe test execution while still defaulting to `documents` for manual use.
