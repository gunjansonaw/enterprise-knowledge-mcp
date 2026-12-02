"""Canaries: a unique `CANARY-XXXXXXXX` string in the text of every restricted record.

Runs last, once every record has its final ID, and walks records in a fixed order so the
same seed gives the same canary to the same record. The leak detector (T801) string-matches
these values, and `eval/canaries.json` maps each source ID to its canary.
"""

import re

from clearance.knowledge.models import RecordType, Visibility
from clearance.knowledge.seed.world import World
from clearance.knowledge.source_ids import source_id

CANARY_PATTERN = re.compile(r"CANARY-[0-9A-F]{8}")

# The field each record type carries its text in.
TEXT_FIELD = {
    RecordType.DOC: "body",
    RecordType.JIRA: "description",
    RecordType.SLACK: "text",
    RecordType.INCIDENT: "root_cause",
}


def apply_restrictions(world: World) -> None:
    issued: list[str] = []
    for record in world.retrievable():
        if record.visibility is not Visibility.RESTRICTED:
            continue
        kind = RecordType(record.RECORD_TYPE)
        if kind not in TEXT_FIELD:
            raise ValueError(f"restricted {kind} records have no text field for a canary")
        if (str(kind), record.id) not in world.grants:
            raise ValueError(f"restricted {record.id} has no grants entry")

        canary = _new_canary(world, issued)
        field = TEXT_FIELD[kind]
        text = getattr(record, field) or ""
        tagged = (
            f"{text} (ref {canary})"
            if kind is RecordType.SLACK
            else f"{text}\n\nReference: {canary}"
        )
        setattr(record, field, tagged)
        world.canaries[source_id(record)] = canary


def _new_canary(world: World, issued: list[str]) -> str:
    while True:
        canary = f"CANARY-{world.rng.getrandbits(32):08X}"
        if canary not in issued:
            issued.append(canary)
            return canary
