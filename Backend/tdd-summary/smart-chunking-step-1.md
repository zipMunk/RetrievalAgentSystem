# Step 1 - Understand Intent

## Functional Requirements

### FR-1: Structure-aware chunk generation
Build chunk generation that respects document structure, especially markdown headings and text paragraph boundaries, before applying token-size limits.

### FR-2: Token-aware chunk windows
Ensure every emitted chunk respects configured token limits with overlap, and that chunk metadata makes the original source and section traceable.

## Assumptions

- The local Qwen tokenizer is the correct token counter because it matches the embedding model used for ingestion.
- A practical first system version should support markdown headings and plain-text paragraphs without requiring external parsing libraries.
