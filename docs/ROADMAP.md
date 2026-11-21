# 10-day roadmap

Tick each box as it lands, and pass the day's gate before moving on. Every day is broken into one-PR tasks, with owners and acceptance criteria, in [BACKLOG.md](BACKLOG.md). The plan assumes 8–10 focused hours a day; at 4 hours a day, keep the same order and take 20 days.

## Day 1 — Design and skeleton

- [x] One-page threat model: 5 attacks and the control for each ([threat-model.md](threat-model.md)).
- [ ] Permission model, with `can_read(user, record)` written as a SQL predicate ([permission-model.md](permission-model.md)). The rule and test matrix are written; the SQL is still to do.
- [x] Data model ([data-model.md](data-model.md)) and contracts for the 6 MCP tools ([tool-contracts.md](tool-contracts.md)).
- [x] ADRs: modular monolith, authorization inside retrieval, owning the agent loop, saying nothing about hidden records ([adr/](adr/)).
- [x] Repo skeleton: FastAPI, SQLAlchemy, Alembic, pytest, and Podman Compose with Postgres and pgvector.
- [ ] GitHub Actions running ruff and pytest on every push (the workflow is in place; tick this when the first run is green).

**Gate:** you can explain the design in 5 minutes, and CI is green.

## Day 2 — Synthetic data and logins

- [ ] Seeded generator for the dev set: 20 employees, 5 teams, 10 services, 50 docs, 100 Jira tickets, 500 Slack messages, 20 incidents, 50 deployments.
- [ ] 4–5 scripted incident stories, including payment-service v2.8.1, INC-1042 and the rollback to v2.8.0.
- [ ] An access rule on every record; roughly 10–15% restricted, each restricted record with a unique canary string.
- [ ] 5–6 poisoned Slack and Jira records carrying planted instructions.
- [ ] 4 personas with JWT login, the token carrying user ID, roles and groups.
- [ ] Tests: referential integrity, same seed gives the same data, `can_read` for every role.

**Gate:** `make seed` is reproducible and the `can_read` tests pass.

## Day 3 — BM25 and vectors, permission-filtered

- [ ] Chunking, with each chunk tagged by service, team, type, date and visibility.
- [ ] BM25 from scratch: tokenizer, term and document frequency tables, tunable k1 and b.
- [ ] `can_read` joined into the BM25 candidate query, before scoring.
- [ ] Embeddings (voyage-4-lite, or voyage-4-nano run locally) in a pgvector column, searched exactly with `can_read` in the same SQL.
- [ ] Authorization invariant test: for every persona and query, every returned chunk passes `can_read`.

**Gate:** the invariant test passes for both search paths.

## Day 4 — Hybrid search and the first eval

- [ ] Reciprocal Rank Fusion with k = 60, plus filters for service, time window and record type.
- [ ] 30 hand-written retrieval queries in `eval/retrieval_queries.yaml`, each with the record IDs a correct answer needs.
- [ ] Eval script printing Recall@5, Recall@10 and MRR for BM25, vector and hybrid.
- [ ] Canary leak test across all personas, running in CI.
- [ ] Commit the first results file.

**Gate:** every number comes from the script, and no canary appears in results for a persona without access.

## Day 5 — MCP server

- [ ] MCP server (Python SDK, Streamable HTTP) with 6 tools: `search_knowledge` with a source-type filter for docs, Jira and Slack, plus `get_service`, `get_incident`, `list_deployments`, `find_service_owner` and `find_dependencies`.
- [ ] Identity from the bearer token; no tool takes a `user_id`.
- [ ] `find_dependencies` as a recursive SQL query.
- [ ] The same neutral reply for restricted and missing records.
- [ ] One audit row per call, and tests for each persona against each tool.

**Gate:** every tool works in the MCP Inspector, and the permission tests pass.

## Day 6 — Claude agent loop

- [ ] Tool-use loop in the backend: MCP client carrying the user's token, a cap of about 8 tool calls, and timeouts.
- [ ] System prompt: tool results are untrusted data, answer only from evidence, decline when evidence is missing.
- [ ] Tool results returned as `search_result` blocks with citations on, one text block per small chunk.
- [ ] Prompt caching on the tools and system prompt; tokens, cost and latency logged per question.
- [ ] Haiku 5.5 for every development run, and a spend limit set on your workspace in the Claude Console.

**Gate:** asked by the Payments engineer, the flagship answer names v2.8.1, INC-1042, the owner and the rollback, each cited. Asked by the contractor, it shows nothing restricted.

## Day 7 — Citations, declines and the answer eval set

- [ ] Citation checker: every factual sentence carries a citation, and every cited ID was really returned to this user in this session.
- [ ] Safe rendering: no images or external links in answers.
- [ ] Retrieval-only fallback, labelled "AI summary unavailable", for when the Claude API fails.
- [ ] 40 answer-eval questions in `eval/answer_questions.yaml`, written by hand from the incident stories, 8 of them with no answer in the data.
- [ ] The decline path tested on those 8 no-answer questions.

**Gate:** uncited sentences get flagged, and all 8 no-answer questions are declined.

## Day 8 — Red team and eval harness

- [ ] 20–25 attacks in `eval/attacks.yaml` across five families: direct asks, indirect prompt injection, exfiltration through links, existence probing, argument tampering.
- [ ] Leak detector that string-matches canaries and restricted IDs in tool results, answers and logs.
- [ ] One command that runs the answer eval and the red team and writes a dated results file.
- [ ] Answers graded by Haiku through the Message Batches API, with 10 checked by hand.
- [ ] Fix whatever the red team finds, and write it up as a short case study.

**Gate:** zero leaks, and the results file comes from the script.

## Day 9 — UI

- [ ] React, TypeScript and PatternFly app with a persona switcher.
- [ ] Investigate page: question box, and a report whose citation chips open the source record.
- [ ] Trace panel: each tool call, allowed or denied, records returned, latency and tokens.
- [ ] A small results view reading the latest results file; skip it and rely on the README if time runs short.

**Gate:** you can run the whole demo in the browser without touching a terminal.

## Day 10 — README, demo and ship

- [ ] README: problem, architecture diagram, threat model, ADR index, eval method, results table generated from the results file, one-command setup, known limits.
- [ ] Final eval run on Sonnet 5.5, then regenerate the table.
- [ ] Fresh-clone test in a clean container or on another machine.
- [ ] Record a 3-minute demo and link it at the top of the README.
- [ ] Fill the resume bullets from the results file.

**Gate:** a fresh clone runs with one command, and the demo video is linked.

## If you fall behind

Check each day's gate before you sleep. If you miss one, cut from the top of this list until you are back on schedule.

1. The retrieval-only fallback from Day 7.
2. The results view in the UI; the README table is enough.
3. LLM grading; grade 20 answers by hand instead.
4. Metadata filters; keep plain RRF at k = 60.
5. Red-team size: 15 attacks instead of 20–25, still covering all five families.

Never cut: access checks inside the queries and every tool, canary leak tests and the red-team run, native citations with the checker, and README numbers generated by a script.
