# ADR-0004: Say nothing about hidden records

- **Status:** Accepted
- **Date:** 2026-11-21

## Context

Confirming that a restricted record exists can be the leak. Answering "Is there a doc about layoffs?" with "Yes, but you can't see it" tells the asker what they wanted to know.

## Decision

A record the caller can't read is treated exactly like a record that doesn't exist. Tools return the same `not_found` reply for both. Answers are built only from what the caller can read, or the agent declines. They never mention hidden records or suggest asking for access.

## Alternatives considered

Tell users that some relevant data is restricted and point them to the owning team. That is friendlier, but it confirms existence and lets a user map hidden topics one question at a time.

## Consequences

- Some users get a thinner answer without knowing more exists.
- Access requests happen outside Clearance.
- Tests require identical tool replies for a hidden record and a nonexistent one, and answers that mention neither.
