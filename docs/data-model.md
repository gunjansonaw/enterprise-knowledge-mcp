# Data model

Every retrievable record has a `visibility` (public, team or restricted) and an `owner_team_id`. Restricted records list who may read them in `access_grants`. Built in M2.

| Table | Key columns |
| --- | --- |
| `teams` | id, name, department, manager_id |
| `employees` | id, name, email, title, team_id, role (ADMIN, MANAGER, ENGINEER, VIEWER), location, status |
| `services` | id, name, description, owner_team_id, criticality, environment, repository, visibility |
| `service_dependencies` | service_id, depends_on_id |
| `documents` | id, title, type, body, author_id, service_id, owner_team_id, visibility, created_at, updated_at |
| `jira_tickets` | id, key, title, description, status, priority, assignee_id, service_id, owner_team_id, visibility, created_at |
| `slack_messages` | id, channel, author_id, text, service_id, owner_team_id, visibility, created_at |
| `incidents` | id, key, title, severity, status, service_id, root_cause, timeline, caused_by_deployment_id, owner_team_id, visibility, started_at, resolved_at |
| `deployments` | id, service_id, version, environment, deployed_by_id, status, owner_team_id, visibility, deployed_at |
| `chunks` | id, record_type, record_id, source_id, title, service_id, text, embedding, token_count, owner_team_id, visibility, created_at |
| `chunk_terms` | term, chunk_id, tf: BM25 postings, rebuilt by `make index` and only read joined to chunks that pass `can_read` |
| `access_grants` | record_type, record_id, principal_type (user or team), principal_id |
| `audit_events` | id, at, user_id, tool, args_hash, decision (allowed or denied), returned_ids, latency_ms |

Primary keys are readable text. For `jira_tickets` and `incidents`, `id` holds the same value as `key` (`ENG-18342`, `INC-1042`), so `can_read` and `access_grants.record_id` always work on `id`.

`role`, `visibility`, `record_type`, `principal_type` and `decision` are stored as VARCHAR with a CHECK constraint rather than native Postgres enums, so migrations stay simple to reverse. `chunks.embedding` is `vector(1024)` (`EMBEDDING_DIM` in `config.py`); changing the width needs a migration.

`incidents.timeline` is a JSONB list of `{"at": <ISO-8601 time>, "event": <text>}` in time order; `get_incident` returns it as is.

Chunks copy `visibility` and `owner_team_id` from their parent record, so search can apply `can_read` without joining back to every source table. They also copy its source ID, title and service, so results and filters need no join either. A chunk's ID is `<record id>#<n>`, and its date is the record's (a doc's last update, an incident's start). Restricted chunks still join `access_grants`.

Source IDs use one format everywhere, in tool results, citations and eval files: `doc://<id>`, `jira://ENG-18342`, `slack://<channel>/<id>`, `incident://INC-1042`, `deploy://<id>`, `service://<name>`.
