"""Source IDs: the one name each record has in tool results, citations and eval files.

Formats are fixed in docs/data-model.md: `doc://doc-0007`, `jira://ENG-18342`,
`slack://payments-oncall/slack-00042`, `incident://INC-1042`, `deploy://dep-0031`,
`service://payment-service`.
"""

from typing import Any

from clearance.knowledge.models import RecordType


def source_id(record: Any) -> str:
    """The source ID of a retrievable record. Chunks are cited by their parent instead."""
    kind = record.RECORD_TYPE
    if kind == RecordType.CHUNK:
        raise ValueError("chunks have no source ID of their own; cite the parent record")
    if kind == RecordType.SLACK:
        return f"slack://{record.channel}/{record.id}"
    return f"{kind}://{record.id}"
