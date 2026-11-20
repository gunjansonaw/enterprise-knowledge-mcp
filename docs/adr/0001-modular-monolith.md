# ADR-0001: One modular app instead of microservices

- **Status:** Proposed
- **Date:** 2026-11-21

## Context

TODO: one developer, one database, synthetic data. What would separate services buy here, and what would they cost?

## Decision

One FastAPI app split into modules (identity, knowledge, search, tools, agent, evals), plus a separate MCP server process that is the only path to data.

## Alternatives considered

TODO: the original spec's eight services behind an API gateway.

## Consequences

TODO: what gets easier, what gets harder, and which module you would split out first, and why.
