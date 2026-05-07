# Scenario: Structure-Aware Token Chunking
- Given: A local markdown or text document is prepared for ingestion and a tokenizer is available from the local Qwen embedding model
- When: The system builds ingestible records from the file
- Then: The document is split by structure first and by token window second, with stable chunk metadata attached to every emitted chunk

## Test Steps

- Case 1 (happy path): A markdown file with multiple headings and long sections is split into multiple chunks whose token counts respect the configured limit
- Case 2 (edge case): The manual ingest script dry-run reports chunk counts greater than file counts when a single file must be split into multiple chunks

## Status
- [x] Write scenario document
- [x] Write solid test according to document
- [x] Run test and watch it failing
- [x] Implement to make test pass
- [x] Run test and confirm it passed
- [x] Refactor implementation without breaking test
- [x] Run test and confirm still passing after refactor

**IMPORTANT**: Only update above status when a step is confirmed complete. Do not hallucinate.
