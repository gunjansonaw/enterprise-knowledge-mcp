# ADR-0003: Run the agent loop in our backend

- **Status:** Accepted
- **Date:** 2026-11-21

## Context

Every tool call must carry the asking user's identity, write an audit row and appear in the trace panel. Tool results must reach Claude as `search_result` blocks, and the citation checker must see exactly what each user was given.

## Decision

The backend runs the Claude tool-use loop and acts as the MCP client, sending the user's token with every tool call.

## Alternatives considered

The Claude API's MCP connector calls MCP servers from Anthropic's side. It is in beta, supports tool calls only, and needs a publicly reachable HTTPS server, so local development would need a tunnel. Identity handling, audit and tracing would also sit partly outside our code.

## Consequences

- We own the loop: step cap, timeouts, retries, and token and cost logging.
- In return, identity, audit and tracing live in one place, and the same loop works against a local MCP server during development.
