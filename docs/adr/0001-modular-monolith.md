# ADR-0001: One modular app instead of microservices

- **Status:** Accepted
- **Date:** 2026-11-21

## Context

One developer builds Clearance in ten days, on synthetic data, against one Postgres database. The original spec split it into eight services behind an API gateway, with Kafka between them. Nothing here has separate teams, separate scaling needs or load that would justify that.

## Decision

One FastAPI app split into modules (identity, knowledge, search, tools, agent, evals), plus a separate MCP server process that is the only path to data.

## Alternatives considered

Eight services behind a gateway. That buys independent deploys and scaling, but each service adds a deploy, configuration, network failure modes and service-to-service auth. None of those solve a problem this project has.

## Consequences

- Easier: one deploy, in-process calls, one test run, and transactions across modules.
- Harder: modules can quietly reach into each other. The agent talks to data only over MCP, and `search` and `knowledge` never import from `agent`.
- First split: the MCP server already runs on its own, because it is the security boundary. Ingestion would be next, once live updates arrive.
