# ADR-0002: Authorization inside retrieval, not after it

- **Status:** Accepted
- **Date:** 2026-11-21

## Context

Filtering after retrieval or ranking causes two problems:

- **Security.** Restricted text has already been fetched and ranked. A bug or an injected instruction anywhere downstream can expose it.
- **Recall.** When the top results are mostly records the caller can't see, filtering leaves a near-empty list and a worse answer.

## Decision

`can_read` runs inside the SQL of the BM25 candidate query, the pgvector query and every MCP tool.

## Alternatives considered

- Filter the top results after ranking: simpler, but it has both problems above.
- Tell the model not to reveal restricted content: a prompt is not a security boundary, and prompt injection defeats it.

## Consequences

- The rule must be one reusable SQL expression (`src/clearance/search/access.py`).
- Vector search does an exact scan at this data size. If an HNSW index is added later, filtered queries can return fewer than k rows; pgvector 0.8's iterative index scans address that.
- An invariant test checks every persona against every query, and every result must pass `can_read`. It needs no LLM, so it runs on every push.
