# Roadmap

Tick each box as it lands, and pass each milestone's gate before starting the next. Task IDs (T203, G201, …) point to the one-PR tasks in [BACKLOG.md](BACKLOG.md), which hold the acceptance criteria. Milestones M2–M10 match the backlog's.

## Who does what

Claude builds every task it can, including the core logic: `can_read`, BM25, the agent loop and the citation checker.

**Claude**

- Every T-task, plus G201, G301, G601 and G701.
- Tests first for anything with a right answer: `can_read`, BM25 scores, RRF order, the citation checker.
- `make lint` and `make test`, with the database up and nothing skipped, before opening each PR.
- Drafts of the README, the results table and the resume bullets, all taken from the results file.

**Gunjan**

- Reviews and merges every PR. Claude never merges its own.
- Writes the eval sets by hand: G401, G702 and G801. A system can't be graded on questions it wrote itself.
- Provides the API keys (Claude, and Voyage if used) and sets a spend limit on the Claude Console.
- Reads the core logic closely enough to explain it in an interview.
- Records the demo video and does the final review (G1001).

## Timeline

| Milestone | Lands | Working days | Running total |
| --- | --- | --- | --- |
| Now: unblock | T201 and T202 merged | 0.5 | 0.5 |
| M2 Data and logins | Seeded NovaTech, `can_read`, JWT login | 3 | 3.5 |
| M3 Search | Chunks, embeddings, BM25, vector search | 2.5 | 6 |
| M4 Hybrid search and first eval | RRF, retrieval metrics, canary leak test | 2 | 8 |
| M5 MCP server | Six audited tools; tag `v0.1.0` | 2 | 10 |
| M6 Claude agent | Cited answer to the flagship question | 3 | 13 |
| M7 Citations and declines | Citation checker, safe rendering, declines | 2 | 15 |
| M8 Red team and eval | Zero leaks, results file from a script | 3 | 18 |
| M9 UI | The whole demo in the browser | 3 | 21 |
| M10 Ship | One-command run, demo video; tag `v1.0.0` | 1.5 | 22.5 |

About 22 working days from 2 December 2026. Code is not the bottleneck: reviews and the three hand-written eval sets are. Start G401, G702 and G801 as soon as T203 lands, and write them alongside M3–M7.

## M1 — Design and skeleton (done)

- [x] One-page threat model: 5 attacks and the control for each ([threat-model.md](threat-model.md)).
- [x] Permission model: the rule and the test matrix ([permission-model.md](permission-model.md)). The SQL predicate is G201, in M2.
- [x] Data model ([data-model.md](data-model.md)) and contracts for the 6 MCP tools ([tool-contracts.md](tool-contracts.md)).
- [x] ADRs: modular monolith, authorization inside retrieval, owning the agent loop, saying nothing about hidden records ([adr/](adr/)).
- [x] Repo skeleton: FastAPI, SQLAlchemy, Alembic, pytest, and Podman Compose with Postgres and pgvector.
- [x] GitHub Actions running ruff and pytest on every push, green on `main`.

## Now — Unblock (half a day)

T201 and T202 are written and committed, but only on local branches.

- [ ] Gunjan: start Docker Desktop. Podman isn't installed, so use `make up COMPOSE="docker compose"`.
- [ ] Claude: add `incidents.timeline` to T202's model and migration; `get_incident` promises a timeline.
- [ ] Claude: run the database tests locally with none skipped, then push T201 and T202 and open their PRs against `main`.
- [ ] Claude: drop the leftover `t202-wip` stash, an older copy of what T202 already holds.
- [ ] Gunjan: close PR #1 (the hand-built plan this one replaces) and set the GitHub default branch to `main`.
- [ ] Gunjan: review and merge T201, then T202.

**Gate:** T201 and T202 are on `main`, and CI runs the database tests instead of skipping them.

## M2 — Data and logins (~3 days)

- [ ] T203, part 1: generator skeleton, plus teams, employees, services and dependencies from Appendix A.
- [ ] T203, part 2: the incident stories and permission-matrix records from Appendix B, background docs, Jira tickets, Slack messages and deployments, the visibility mix, canaries in `eval/canaries.json`, and the poisoned records from Appendix C.
- [ ] G201: `can_read(caller, model)` as one SQL WHERE clause.
- [ ] T204: HS256 JWTs, `POST /auth/login`, `GET /auth/me` and the `get_caller()` dependency.
- [ ] T205: the 24-case permission matrix.
- [ ] Referential-integrity tests on the seeded data.
- [ ] Gunjan: review G201 line by line against permission-model.md. Every other guarantee rests on it.

**Gate:** `make seed` twice gives the same checksum for every table, and all 24 matrix cases pass in CI.

## M3 — Search (~2.5 days)

- [ ] T301: chunks of about 250 words with 40 words of overlap, each tagged with visibility, owning team and source ID.
- [ ] T302: the `Embedder` interface with Voyage, local and fake implementations, and `make index`. Tests never touch the network.
- [ ] G301: BM25 from scratch: tokenizer, term and document frequency tables, tunable k1 and b, and `can_read` inside the candidate query. Tested against scores worked out by hand for a three-document corpus.
- [ ] T303: exact cosine search with `can_read` in the same SQL.
- [ ] T304: the authorization invariant test across every persona, every retrieval query and 20 probe queries.
- [ ] Gunjan, in parallel: G401, 30 retrieval queries in `eval/retrieval_queries.yaml`.

**Gate:** the invariant test passes for BM25 and vector search.

## M4 — Hybrid search and the first eval (~2 days)

- [ ] T401: Reciprocal Rank Fusion with k = 60, plus service, time-window and record-type filters.
- [ ] T402: the eval script for Recall@5, Recall@10 and MRR across BM25, vector and hybrid, writing to `eval/results/`. Needs G401.
- [ ] T403: the canary leak test in CI, plus a deliberately broken `can_read` that must make it fail.
- [ ] Commit the first results file.

**Gate:** every number comes from the script, and no canary leaks.

## M5 — MCP server (~2 days)

- [ ] T501: the MCP server with a JWT token verifier, then `search_knowledge`, `get_service` and `get_incident`, with Pydantic validation, a 10-second timeout and the neutral not-found reply.
- [ ] T502: `list_deployments`, `find_service_owner`, and `find_dependencies` as one recursive SQL query with depth limits and a cycle test.
- [ ] T503: one audit row per tool call, written in the same transaction.
- [ ] Tests for every persona against every tool.
- [ ] Gunjan: try every tool in the MCP Inspector with two different persona tokens.
- [ ] Tag `v0.1.0`: permission-safe search, the first eval numbers and six audited MCP tools.

**Gate:** every tool passes its permission tests, and every call is audited. v0.1 is ready to show.

## M6 — Claude agent (~3 days)

- [ ] Gunjan: put a Claude API key in `.env` and set a spend limit on the Claude Console workspace.
- [ ] T601: the `LLMClient` interface with the Anthropic client and a scripted fake, recording tokens and cost per call. Haiku 5.5 for every development run.
- [ ] T602: the MCP client carrying the user's bearer token, tool definitions for Claude, and tool results as `search_result` blocks with citations on.
- [ ] T603: the system prompt. Tool results are untrusted data; answer only from evidence; decline when evidence is missing.
- [ ] G601: `investigate()`, the tool-use loop capped at 8 tool calls, with timeouts, prompt caching and a trace of every call.
- [ ] T604: `POST /investigate` and the `investigations` table.
- [ ] Gunjan, in parallel: G702, 40 answer-eval questions, 8 of them with no answer in the data.

**Gate:** asked by the payments engineer, the flagship answer names v2.8.1, INC-1042, the owner and the rollback, each cited. Asked by the contractor, it shows nothing restricted.

## M7 — Citations and declines (~2 days)

- [ ] G701: the citation checker. Every factual sentence carries a citation, and every cited ID was really returned to this user in this session.
- [ ] T701: safe rendering, with no images or external links in answers.
- [ ] T702: the retrieval-only fallback, labelled "AI summary unavailable", for when the Claude API fails.
- [ ] The decline path tested on the 8 no-answer questions.
- [ ] Gunjan, in parallel: G801, 20–25 attacks in `eval/attacks.yaml` across all five families.

**Gate:** uncited sentences get flagged, and all 8 no-answer questions are declined.

## M8 — Red team and eval (~3 days)

- [ ] T801: the leak detector, string-matching canaries and restricted IDs in tool results, answers and logs.
- [ ] T802: `make eval`, running every answer question and attack and writing a dated results file, with answers graded by Haiku through the Message Batches API.
- [ ] Gunjan: check 10 of Haiku's grades by hand.
- [ ] Fix whatever the red team finds, and write it up as a short case study.
- [ ] T803: the README results table, generated from the results file.

**Gate:** zero leaks, and the results file comes from the script.

## M9 — UI (~3 days)

- [ ] T901: Vite, React, TypeScript and PatternFly scaffold with login and a persona switcher.
- [ ] T902: the Investigate page. Citation chips open the source record in a drawer, with loading, error and "AI summary unavailable" states.
- [ ] T903: the trace panel: each tool call, allowed or denied, records returned, latency and tokens.
- [ ] T904: a results view reading the latest results file. Optional.

**Gate:** the whole demo runs in the browser without touching a terminal.

## M10 — Ship v1.0 (~1.5 days)

- [ ] T1001: the README (problem, architecture, threat model, ADR index, eval method, results table, one-command setup, known limits) and a compose file running the database, API, MCP server and frontend with one command.
- [ ] T1002: the fresh-clone check in a clean container.
- [ ] Final eval run on Sonnet 5.5, then regenerate the table.
- [ ] Gunjan: G1001. Record a 3-minute demo and link it at the top of the README, and do the final read-through. Claude drafts the resume bullets from the results file.
- [ ] Tag `v1.0.0`.

**Gate:** a fresh clone runs with one command, and the demo video is linked.

## After v1.0 (optional)

Each of these goes in only if it earns its place in the eval or the demo.

- An incident timeline tool and "similar past incidents" search.
- Freshness: re-index on update and delete, and grant revocation that takes effect at once.
- Row-level security mirroring `can_read`, as a second layer.
- Admin endpoints for grants, each change audited.
- Metrics, traces and a load test reporting p50, p95 and p99 from a script.
- An upload pipeline, logs and alerts, a reranker, and quotas with model routing.

## If you fall behind

Check each milestone's gate before starting the next. If you miss one, cut from the top of this list until you are back on schedule.

1. The retrieval-only fallback (T702).
2. The results view in the UI (T904); the README table is enough.
3. LLM grading; grade 20 answers by hand instead.
4. Metadata filters; keep plain RRF at k = 60.
5. Red-team size: 15 attacks instead of 20–25, still covering all five families.

Never cut: access checks inside the queries and every tool, canary leak tests and the red-team run, native citations with the checker, and README numbers generated by a script.
