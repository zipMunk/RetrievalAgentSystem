# Step 5 - Refactor for Maintainability

## Refactorings Completed

- Added reusable file discovery and document-building helpers in `app/pipeline/file_loader.py`
- Kept the CLI entry point in `scripts/ingest_local_documents.py` thin by reusing existing settings and ingest pipeline
- Added `sample_docs/` as deterministic manual smoke input

All tests still pass after refactoring. Scenario documents updated.
