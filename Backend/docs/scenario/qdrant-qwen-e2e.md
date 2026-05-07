# Scenario: Qwen Embedding to Qdrant Retrieval
- Given: The local `Qwen/Qwen3-Embedding-0.6B` model is available in `Backend/models/` and Qdrant is running on `localhost:6333`
- When: Sample documents are embedded, inserted into a disposable Qdrant collection, and the API receives a related retrieval query
- Then: The retrieval endpoint returns Dify-compatible records from Qdrant instead of the in-memory fallback

## Test Steps

- Case 1 (happy path): Create a disposable collection, embed and upsert two sample documents, call `POST /api/retrieval`, and verify the most relevant document is returned with metadata
- Case 2 (edge case): Query the same collection with unrelated text and verify the response remains well-formed while respecting top-k and score output constraints

## Status
- [x] Write scenario document
- [x] Write solid test according to document
- [x] Run test and watch it failing
- [x] Implement to make test pass
- [x] Run test and confirm it passed
- [x] Refactor implementation without breaking test
- [x] Run test and confirm still passing after refactor

**IMPORTANT**: Only update above status when a step is confirmed complete. Do not hallucinate.
