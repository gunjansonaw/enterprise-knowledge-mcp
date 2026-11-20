# ADR-0002: Authorization inside retrieval, not after it

- **Status:** Proposed
- **Date:** 2026-11-21

## Context

TODO: why filtering after retrieval or ranking is not a security boundary, and what it does to recall when the top results are records the caller can't see.

## Decision

`can_read` runs inside the SQL of the BM25 candidate query, the pgvector query and every MCP tool.

## Alternatives considered

TODO: filtering the top-k after ranking; telling the model not to reveal restricted content.

## Consequences

TODO: exact vector search versus HNSW (pgvector's iterative index scans for filtered queries), and how the invariant test proves the rule.
