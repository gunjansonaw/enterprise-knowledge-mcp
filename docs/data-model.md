# Data model

Every retrievable record has a `visibility` (public, team or restricted) and an `owner_team_id`. Restricted records list who may read them in `access_grants`. Built in Week 1.

| Table | Key columns |
| --- | --- |
| `teams` | id, name, department, manager_id |
| `employees` | id, name, email, title, team_id, role (ADMIN, MANAGER, ENGINEER, VIEWER), location, status |
| `services` | id, name, description, owner_team_id, criticality, environment, repository, visibility |
| `service_dependencies` | service_id, depends_on_id |
| `documents` | id, title, type, author_id, service_id, owner_team_id, visibility, created_at, updated_at |
| `jira_tickets` | id, key, title, description, status, priority, assignee_id, service_id, owner_team_id, visibility, created_at |
| `slack_messages` | id, channel, author_id, text, service_id, owner_team_id, visibility, created_at |
| `incidents` | id, key, title, severity, status, service_id, root_cause, caused_by_deployment_id, owner_team_id, visibility, started_at, resolved_at |
| `deployments` | id, service_id, version, environment, deployed_by_id, status, owner_team_id, visibility, deployed_at |
| `chunks` | id, record_type, record_id, text, embedding, owner_team_id, visibility, created_at |
| `access_grants` | record_type, record_id, principal_type (user or team), principal_id |
| `audit_events` | id, at, user_id, tool, args_hash, decision (allowed or denied), returned_ids, latency_ms |

Chunks copy `visibility` and `owner_team_id` from their parent record, so search can apply `can_read` without joining back to every source table. Restricted chunks still join `access_grants`.

Source IDs use one format everywhere, in tool results, citations and eval files: `doc://<id>`, `jira://ENG-18342`, `slack://<channel>/<id>`, `incident://INC-1042`, `deploy://<id>`, `service://<name>`.
