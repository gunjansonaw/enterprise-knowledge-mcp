# MCP tool contracts

Written on Day 1, built on Day 5.

Rules for every tool: identity comes from the bearer token, never from arguments; every query applies `can_read` inside its SQL; a restricted record and a missing record get the same neutral reply; every call writes an audit row.

| Tool | Purpose | Inputs | Output | Errors |
| --- | --- | --- | --- | --- |
| `search_knowledge` | Hybrid search over docs, Jira and Slack, with a source-type filter | TODO | TODO | TODO |
| `get_service` | One service: owning team, criticality, repository | TODO | TODO | TODO |
| `get_incident` | One incident: severity, timeline, root cause | TODO | TODO | TODO |
| `list_deployments` | Deployments of a service within a time window | TODO | TODO | TODO |
| `find_service_owner` | The team that owns a service | TODO | TODO | TODO |
| `find_dependencies` | Upstream and downstream services, using recursive SQL | TODO | TODO | TODO |
