# Scenario: Continuity-Aware Adjacent Chunk Expansion
- Given: Neighboring chunks from the same source document have chunk indices and continuity metadata stored in Qdrant
- When: The retrieval endpoint returns an anchor chunk with sufficiently high continuity to one or more adjacent chunks
- Then: The service expands the anchor result with neighboring chunk content in index order instead of returning only the isolated anchor chunk

## Test Steps

- Case 1 (happy path): A middle chunk with high continuity to both neighbors should return merged content containing previous, current, and next chunk text
- Case 2 (edge case): A chunk with low continuity scores should remain unexpanded and return only the anchor content

## Status
- [x] Write scenario document
- [x] Write solid test according to document
- [x] Run test and watch it failing
- [x] Implement to make test pass
- [x] Run test and confirm it passed
- [x] Refactor implementation without breaking test
- [x] Run test and confirm still passing after refactor

**IMPORTANT**: Only update above status when a step is confirmed complete. Do not hallucinate.
