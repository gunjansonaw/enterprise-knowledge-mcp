# MCP tool contracts

Built in Weeks 8–9.

Rules for every tool: identity comes from the bearer token, never from arguments; every query applies `can_read` inside its SQL; a restricted record and a missing record get the same `not_found` reply; every call writes an audit row. Errors return `{"error": "<code>", "message": "<text>"}` with code `invalid_input`, `not_found` or `timeout`.

| Tool | Purpose | Inputs | Output |
| --- | --- | --- | --- |
| `search_knowledge` | Hybrid search over docs, Jira and Slack | `query`; optional `source_types` (doc, jira, slack), `service`, `since`, `until`; `limit` 1–20, default 8 | Results as `search_result` blocks: source ID, title, chunk text, record type, date |
| `get_service` | One service from the catalog | `service` (name) | Name, owning team, criticality, repository, environment |
| `get_incident` | One incident | `key`, such as `INC-1042` | Key, title, severity, status, service, timeline, root cause, linked tickets and deployments |
| `list_deployments` | Deployments of a service in a time window | `service`, `since`, `until`; `limit` 1–50, default 10 | Version, environment, deployed by, status, time |
| `find_service_owner` | Who owns a service | `service` | Owning team and its manager |
| `find_dependencies` | Services a service depends on, or that depend on it | `service`; `direction` (upstream, downstream or both); `depth` 1–3, default 1 | Services with their depth and criticality, from a recursive SQL query |
