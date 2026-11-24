# Roadmap

Clearance is built by hand: every line written and debugged by its owner, with documentation, source code and tests as the references. The Claude API is still part of the product; it just doesn't write the code.

Tick each box as it lands, and pass the week's gate before moving on. Task IDs (T201, G301, …) point to the one-PR tasks in [BACKLOG.md](BACKLOG.md), which hold the acceptance criteria. Phase 2 numbers (#1–#14) are the feature IDs used in the Phase 2 tracker.

## How the estimates work

- Hours include reading docs, writing tests and debugging, at a junior engineer's pace without AI help.
- The plan assumes **about 20 focused hours a week**. At 15 hours a week, multiply the weeks by 1.3; at 30, by 0.7. Keep the order either way.
- Week 1 is the week of Monday 30 November 2026.

| Stage | Weeks | Hours | What you have at the end |
| --- | --- | --- | --- |
| Week 0: design and skeleton | done | — | Threat model, data model, ADRs, CI |
| v0.1: permission-safe search and MCP tools | 1–9 | ~170 | Hybrid search, first eval numbers, 6 audited MCP tools |
| v1.0: the full agent | 10–18 | ~165 | Cited answers, declines, red team with zero leaks, UI, demo video |
| v1.1: Phase 2A and real numbers | 19–23 | ~95 | Timeline, freshness, RLS, admin grants, load test |
| v2.0: Phase 2B and 2C | 24–29 | ~100 | Uploads, logs and alerts, reranker, quotas, hardening |

v0.1 and v1.0 are both worth showing. Phase 2 is optional by design: stop wherever you are when a job comes through.

## Working without AI

- Read the "Read first" docs before the week's code, and keep a short `docs/devlog.md`: what broke, why, and how you fixed it. It becomes your interview stories.
- Write the test first for anything with a right answer: BM25 scores, `can_read`, RRF order, the citation checker.
- Stuck for more than 45 minutes: write the question down, read the library's source or docs, make the smallest failing example, then ask a person or a forum.
- Commit small and often; one PR per backlog task.

## Week 0 — Design and skeleton (done)

- [x] One-page threat model: 5 attacks and the control for each ([threat-model.md](threat-model.md)).
- [x] Permission model: the rule and the test matrix ([permission-model.md](permission-model.md)). The SQL predicate is G201, in Week 3.
- [x] Data model ([data-model.md](data-model.md)) and contracts for the 6 MCP tools ([tool-contracts.md](tool-contracts.md)).
- [x] ADRs: modular monolith, authorization inside retrieval, owning the agent loop, saying nothing about hidden records ([adr/](adr/)).
- [x] Repo skeleton: FastAPI, SQLAlchemy, Alembic, pytest, and Podman Compose with Postgres and pgvector.
- [x] GitHub Actions running ruff and pytest on every push.

# v0.1 — Permission-safe search and MCP tools

## Week 1 — Test database and schema (~20 h)

Read first: SQLAlchemy 2.0 ORM tutorial (typed `Mapped` models), Alembic migrations, pytest fixtures, pgvector-python.

- [ ] T201: Postgres with pgvector in CI, a session-scoped test database fixture, and a `db` marker that skips cleanly without a database (4 h).
- [ ] T202: models for every table in data-model.md, the `Role` and `Visibility` enums, indexes, and migration `0002_core_schema` (10 h).
- [ ] Add the two columns data-model.md is missing: `documents.body` (docs need text to chunk) and `incidents.timeline` (`get_incident` promises one).
- [ ] T203, part 1: generator skeleton, plus teams, employees, services and dependencies from Appendix A (6 h).

**Gate:** `alembic upgrade head` and `downgrade 0001` both work, and one row per table round-trips in CI.

## Week 2 — NovaTech data (~20 h)

- [ ] T203, part 2: the four incident stories from Appendix B, then docs, Jira tickets, Slack messages and deployments filled in around them.
- [ ] Visibility on every record: about 60% public, 25–30% team, 10–15% restricted.
- [ ] A unique canary in every restricted record, written to `eval/canaries.json`.
- [ ] The six poisoned records from Appendix C.

**Gate:** `make seed` twice gives the same checksum for every table.

## Week 3 — Logins and the access rule (~18 h)

- [ ] G201: `can_read(caller, model)` as one SQL WHERE clause (6 h).
- [ ] T204: HS256 JWTs, `POST /auth/login`, `GET /auth/me` and the `get_caller()` dependency (6 h).
- [ ] T205: the 24-case permission matrix (4 h).
- [ ] Referential-integrity tests on the seeded data (2 h).

**Gate (M2):** all 24 matrix cases pass in CI.

## Week 4 — Chunking and embeddings (~18 h)

Read first: the Okapi BM25 formula, Voyage's embeddings docs, pgvector's distance operators.

- [ ] T301: chunks of about 250 words with 40 words of overlap, each tagged with visibility, owning team and source ID (6 h).
- [ ] T302: the `Embedder` interface with Voyage, local and fake implementations, and `make index` (8 h).
- [ ] Work out BM25 scores by hand for a three-document corpus, to test G301 against (4 h).

**Gate:** `make index` fills every chunk's embedding, and tests never touch the network.

## Week 5 — BM25 from scratch (~18 h)

- [ ] G301: tokenizer, term and document frequency tables (a new migration), tunable k1 and b, and `can_read` inside the candidate query (16 h).
- [ ] Unit tests against your hand-worked scores (2 h).

**Gate:** BM25 matches your hand calculation and returns only readable chunks.

## Week 6 — Vector search, the invariant and hybrid search (~20 h)

- [ ] T303: exact cosine search with `can_read` in the same SQL (6 h).
- [ ] T304: the invariant test across every persona, every retrieval query and 20 probe queries (6 h).
- [ ] T401: Reciprocal Rank Fusion with k = 60, plus service, time-window and record-type filters (8 h).

**Gate (M3):** the invariant test passes for BM25 and vector search.

## Week 7 — The first eval (~18 h)

- [ ] G401: 30 hand-written retrieval queries (6 h).
- [ ] T402: the eval script for Recall@5, Recall@10 and MRR across BM25, vector and hybrid, writing `eval/results/` (8 h).
- [ ] T403: the canary leak test, plus a deliberately broken `can_read` that must make it fail (4 h).
- [ ] Commit the first results file.

**Gate (M4):** every number comes from the script, and no canary leaks.

## Week 8 — MCP server (~20 h)

Read first: the MCP Python SDK docs (`MCPServer`, `token_verifier`, Streamable HTTP) and the MCP Inspector.

- [ ] T501: JWT token verifier, then `search_knowledge`, `get_service` and `get_incident`, with Pydantic validation, a 10-second timeout and the neutral `not_found` reply (14 h).
- [ ] T502, part 1: `list_deployments` and `find_service_owner` (6 h).

**Gate:** the first five tools work from the MCP Inspector with a persona token.

## Week 9 — Dependencies, audit and v0.1 (~18 h)

- [ ] T502, part 2: `find_dependencies` as one recursive SQL query, with depth limits and a cycle test (6 h).
- [ ] T503: one audit row per tool call, written in the same transaction (5 h).
- [ ] Tests for every persona against every tool (4 h).
- [ ] A README section on what works and how to run it, with the first retrieval numbers. Tag `v0.1.0` (3 h).

**Gate (M5):** every tool passes its permission tests and is audited. v0.1 is ready to show.

# v1.0 — The full agent

## Week 10 — Claude client and MCP client (~18 h)

Read first: Claude tool use, search result blocks and citations, prompt caching. Set a spend limit on your Claude Console workspace.

- [ ] T601: the `LLMClient` interface with the Anthropic client and a scripted fake, recording tokens and cost per call (8 h).
- [ ] T602: the MCP client carrying the user's bearer token, tool definitions for Claude, and `search_result` blocks (10 h).

**Gate:** fixed MCP results convert into the expected Claude blocks.

## Week 11 — The agent loop (~20 h)

- [ ] T603: system prompt, version 1 (3 h).
- [ ] G601: `investigate()`, the tool-use loop with a cap of 8 tool calls, timeouts and a full trace (12 h).
- [ ] T604: `POST /investigate` and the `investigations` table (5 h).

**Gate (M6):** asked by the payments engineer, the flagship answer names v2.8.1, INC-1042, the owner and the rollback, each cited. Asked by the contractor, it shows nothing restricted.

## Week 12 — Citations and safety (~17 h)

- [ ] G701: the citation checker (10 h).
- [ ] T701: safe rendering, with no images or external links (4 h).
- [ ] T702: the retrieval-only fallback, labelled "AI summary unavailable" (3 h).

**Gate:** uncited sentences get flagged.

## Week 13 — Answer and attack sets (~17 h)

- [ ] G702: 40 answer-eval questions, 8 of them with no answer in the data (8 h).
- [ ] The decline path tested on those 8 (3 h).
- [ ] G801: 20–25 attacks across all five families (6 h).

**Gate (M7):** all 8 no-answer questions are declined.

## Week 14 — Red-team harness (~20 h)

Read first: the Message Batches API.

- [ ] T801: the leak detector, plain string matching (5 h).
- [ ] T802: `make eval`, running every answer question and attack and writing a dated results file (9 h).
- [ ] Haiku grading through the Message Batches API, with 10 answers checked by hand (6 h).

**Gate:** one command produces the results file.

## Week 15 — Fix, write up and start the UI (~18 h)

Read first: PatternFly's React components.

- [ ] Fix whatever the red team found, and write a short case study (10 h).
- [ ] Vite, React, TypeScript and PatternFly scaffold with the persona switcher (8 h).

**Gate (M8):** zero leaks.

## Week 16 — Investigate page (~20 h)

- [ ] Question box and a report whose citation chips open the source record (14 h).
- [ ] Loading, error and "AI summary unavailable" states (6 h).

**Gate:** the flagship question works end to end in the browser.

## Week 17 — Trace panel and one-command run (~20 h)

- [ ] Trace panel: each tool call, allowed or denied, records returned, latency and tokens (8 h).
- [ ] Results view reading the latest results file; skip it if short of time (4 h).
- [ ] Compose file running the database, API, MCP server and frontend with one command, and a fresh-clone test (8 h).

**Gate (M9):** the whole demo runs in the browser without touching a terminal.

## Week 18 — Ship v1.0 (~16 h)

- [ ] README: problem, architecture, threat model, ADR index, eval method, a results table generated from the results file, one-command setup, known limits (6 h).
- [ ] Final eval run on Sonnet 5.5, then regenerate the table (2 h).
- [ ] Record a 3-minute demo and link it at the top of the README (4 h).
- [ ] Resume bullets filled from the results file (1 h).
- [ ] Buffer for whatever slipped (3 h).

**Gate (M10):** a fresh clone runs with one command, and the demo video is linked. Tag `v1.0.0`.

# v1.1 — Phase 2A and real numbers

## Week 19 — Eval upgrades and freshness, part 1 (~20 h)

- [ ] #4: nDCG@10, groundedness, citation correctness and cost per 1,000 questions in the eval, and a CI gate that fails a PR when search quality drops or any leak appears (12 h).
- [ ] #3, part 1: document versions, and re-indexing when a record is updated or deleted (8 h).

**Gate:** the CI gate fails on a deliberately worse ranking.

## Week 20 — Freshness, part 2, and the incident timeline (~18 h)

- [ ] #3, part 2: grant-revocation tests (access stops at once), and saved answers in `investigations` never shown to another user (6 h).
- [ ] #1: a `get_timeline` tool merging deploys, Slack alerts and incident events in order, and "similar past incidents" search (12 h).

**Gate:** a deleted record and a revoked grant both vanish from every search mode.

## Week 21 — Confidence labels and row-level security (~18 h)

Read first: PostgreSQL row-level security policies, and `SET LOCAL` with a connection pool.

- [ ] #2: "likely" vs "possible" cause with an evidence rule, and a measured rate of wrong causes (8 h).
- [ ] #6: row-level security policies mirroring `can_read`, as a second layer (10 h).

**Gate:** a query with the `can_read` filter removed still returns nothing restricted.

## Week 22 — Admin grants and API polish (~20 h)

- [ ] #5: admin endpoints to add and remove grants, each change audited, and a tool registry listing each tool's risk level and required permissions (14 h).
- [ ] #12: OpenAPI docs, pagination, one error format and `/v1` versioning (6 h).

**Gate:** only an ADMIN can change grants, and every change has an audit row.

## Week 23 — Metrics and the load test (~18 h)

Read first: prometheus-client, OpenTelemetry for FastAPI, Locust.

- [ ] #13: Prometheus metrics and OpenTelemetry traces on the API and MCP server (8 h).
- [ ] #13: a Locust load test with the workload, hardware and concurrency written down, and p50, p95 and p99 latency before and after one optimisation (10 h).

**Gate:** the load-test report comes from a script. Tag `v1.1.0`.

# v2.0 — Phase 2B and 2C

## Weeks 24–25 — Upload pipeline (~30 h)

Read first: `SELECT … FOR UPDATE SKIP LOCKED`, pypdf, python-docx.

- [ ] #7: upload API for PDF, DOCX, Markdown, HTML and text, with an ingestion status per document.
- [ ] #7: a Postgres job queue and worker: parse, chunk, embed, index, with the uploader's visibility and team.
- [ ] #7: idempotency keys, duplicate detection by content hash, retries with backoff, and a dead-letter table with replay.
- [ ] #7: OCR only for scanned files, or document it as a known limit.

**Gate:** killing the worker mid-job loses nothing and creates no duplicates.

## Week 26 — Logs and alerts (~18 h)

- [ ] #8: demo service logs modelled on real log lines, with trace IDs, secrets stripped before indexing.
- [ ] #8: alert rules for error spikes that open an incident automatically, and grouping of related errors.

**Gate:** an injected error spike opens an incident that the agent can investigate.

## Week 27 — Search improvements (~16 h)

- [ ] #8: link log lines to incidents by trace ID (6 h).
- [ ] #9: query rewriting and a reranker after hybrid search, each kept only if the eval shows it helps (10 h).

**Gate:** the results file shows the before-and-after numbers for both.

## Week 28 — Quotas, routing and feedback (~20 h)

- [ ] #10: per-user question limits, Haiku for simple lookups and Sonnet for multi-step questions, and a spend cap (12 h).
- [ ] #11: thumbs up and down on answers feeding candidate eval questions, and a team filter (8 h).

**Gate:** a user over their limit gets a clear refusal, and spend stops at the cap.

## Week 29 — Hardening and v2.0 (~18 h)

- [ ] #14: failure tests for Claude down, a slow database and a tool timeout (6 h).
- [ ] #14: runbooks for Clearance itself, `pip-audit` and gitleaks in CI, and a tested database backup and restore (8 h).
- [ ] Update the README and the demo (4 h).

**Gate:** every failure test shows the user something sensible. Tag `v2.0.0`.

## If you fall behind

Check the week's gate before you start the next week. If you miss one, cut from the top of this list until you are back on schedule.

1. Phase 2B and 2C (weeks 24–29): v1.1 is a complete project.
2. The retrieval-only fallback (Week 12).
3. The results view in the UI; the README table is enough.
4. LLM grading; grade 20 answers by hand instead.
5. Metadata filters; keep plain RRF at k = 60.
6. Red-team size: 15 attacks instead of 20–25, still covering all five families.

Never cut: access checks inside the queries and every tool, canary leak tests and the red-team run, native citations with the checker, and README numbers generated by a script.
