# Step 5 - Refactor for Maintainability

## Refactorings Completed

- Extracted reusable local embedder into `app/embedding/qwen.py`
- Centralized ingest logic in `app/pipeline/ingest.py`
- Extended `QdrantStore` to support collection lifecycle, upsert, and vector search
- Switched Qdrant client access to gRPC-preferred mode to avoid local HTTP 502 issues in this environment

All tests still pass after refactoring. Scenario documents updated.
