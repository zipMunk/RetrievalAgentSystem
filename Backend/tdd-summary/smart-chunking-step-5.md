# Step 5 - Refactor for Maintainability

## Refactorings Completed

- Introduced dedicated `app/pipeline/chunking.py` for structure-aware and token-aware chunking
- Reused the local Qwen tokenizer through `get_local_qwen_tokenizer()` to avoid duplicate token counting logic
- Kept file discovery, chunking, embedding, and Qdrant ingestion as separate layers

All tests still pass after refactoring. Scenario documents updated.
