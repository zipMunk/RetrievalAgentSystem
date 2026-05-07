# Scenario: Manual Local Document Ingestion
- Given: A local directory contains `.md` and `.txt` files and the local Qwen embedding model plus Qdrant are available
- When: The manual ingestion script is executed against that directory
- Then: The script reads supported files, builds document records, embeds them, and writes them into the configured Qdrant collection

## Test Steps

- Case 1 (happy path): Ingest a directory containing one `.md` and one `.txt` file into a disposable collection and verify retrieval returns one of the ingested records
- Case 2 (edge case): Run the script against an empty directory and verify it exits with validation failure instead of silently succeeding

## Status
- [x] Write scenario document
- [x] Write solid test according to document
- [x] Run test and watch it failing
- [x] Implement to make test pass
- [x] Run test and confirm it passed
- [x] Refactor implementation without breaking test
- [x] Run test and confirm still passing after refactor

**IMPORTANT**: Only update above status when a step is confirmed complete. Do not hallucinate.
