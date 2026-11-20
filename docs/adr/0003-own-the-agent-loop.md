# ADR-0003: Run the agent loop in our backend

- **Status:** Proposed
- **Date:** 2026-11-21

## Context

TODO: where identity, audit logging and tracing have to live, and who must see every tool call.

## Decision

The backend runs the Claude tool-use loop and acts as the MCP client, sending the user's token with every tool call.

## Alternatives considered

TODO: the Claude API's MCP connector, which is in beta, supports tool calls only, and needs a publicly reachable HTTPS server.

## Consequences

TODO
