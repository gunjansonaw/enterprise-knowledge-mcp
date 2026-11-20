"""Data model (designed on Day 1, built on Day 2).

Tables to add: Employee, Team, Service, ServiceDependency, Document, Chunk, JiraTicket,
SlackMessage, Incident, Deployment, AccessRule, AuditEvent.

Every retrievable record carries a visibility level and an owning team, so the access rule
can join on them inside every query.
"""

from clearance.db import Base

__all__ = ["Base"]
