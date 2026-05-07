# Step 5 - Refactor for Maintainability

## Refactorings Completed

- Isolated post-retrieval expansion logic in `app/retrieval/adjacent_expander.py`
- Kept `QdrantStore` focused on data access by adding only a minimal source-window query helper
- Preserved existing API response shape and fallback flow while making expansion configurable

All tests still pass after refactoring. Scenario documents updated.
