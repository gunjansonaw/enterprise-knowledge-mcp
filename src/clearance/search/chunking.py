"""Chunking: split every searchable record into pieces of about 250 words.

Docs, Jira tickets, Slack messages and incidents are chunked. Each chunk copies its record's
visibility, owner team, source ID, title and service, so search applies `can_read` and
filters on the chunk alone. Chunks are derived data: `rebuild_chunks` throws them all away
and makes them again, in a fixed order, so the same records always give the same chunks.
"""

import re
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from clearance.knowledge.models import Chunk, Document, Incident, JiraTicket, SlackMessage
from clearance.knowledge.source_ids import source_id

TARGET_WORDS = 250
OVERLAP_WORDS = 40
CHUNKED_MODELS = (Document, JiraTicket, SlackMessage, Incident)

_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")


def split_text(text: str, target: int = TARGET_WORDS, overlap: int = OVERLAP_WORDS) -> list[str]:
    """Split text into pieces of at most `target` words.

    Each piece after the first repeats the last `overlap` words of the one before. A piece
    ends at a paragraph break when one falls in the back half of its window; otherwise it ends
    mid-paragraph at `target` words. Paragraph breaks inside a piece are kept.
    """
    if not 0 <= overlap < target // 2:
        raise ValueError("overlap must be at least 0 and less than half the target")

    words: list[str] = []
    paragraph_starts: list[int] = []
    for paragraph in _PARAGRAPH_BREAK.split(text.strip()):
        tokens = paragraph.split()
        if tokens:
            paragraph_starts.append(len(words))
            words.extend(tokens)
    if not words:
        return []

    pieces: list[str] = []
    start = 0
    while True:
        end = min(start + target, len(words))
        if end < len(words):
            breaks = [b for b in paragraph_starts if start + target // 2 < b <= end]
            if breaks:
                end = breaks[-1]
        pieces.append(_join(words, paragraph_starts, start, end))
        if end == len(words):
            return pieces
        start = end - overlap


def _join(words: list[str], paragraph_starts: list[int], start: int, end: int) -> str:
    parts = [words[start]]
    for i in range(start + 1, end):
        parts.append(("\n\n" if i in paragraph_starts else " ") + words[i])
    return "".join(parts)


def _title_and_text(record: Any) -> tuple[str, str]:
    """What a record shows in results (its title) and what search reads (its text).

    The text starts with the title, and tickets and incidents lead with their key, so
    searching "ENG-18342" or "INC-1042" finds them.
    """
    if isinstance(record, Document):
        return record.title, f"{record.title}\n\n{record.body}"
    if isinstance(record, JiraTicket):
        title = f"{record.key}: {record.title}"
        return title, f"{title}\n\n{record.description}"
    if isinstance(record, Incident):
        title = f"{record.key}: {record.title}"
        return title, f"{title}\n\n{record.root_cause}" if record.root_cause else title
    if isinstance(record, SlackMessage):
        return f"#{record.channel}", record.text
    raise TypeError(f"{type(record).__name__} records are not chunked")


def _record_date(record: Any):
    if isinstance(record, Document):
        return record.updated_at
    if isinstance(record, Incident):
        return record.started_at
    return record.created_at


def chunk_record(record: Any) -> list[Chunk]:
    """The chunks of one record, numbered `<record id>#0`, `#1`, and so on."""
    title, text = _title_and_text(record)
    return [
        Chunk(
            id=f"{record.id}#{n}",
            record_type=record.RECORD_TYPE,
            record_id=record.id,
            source_id=source_id(record),
            title=title,
            service_id=record.service_id,
            text=piece,
            embedding=None,
            created_at=_record_date(record),
            owner_team_id=record.owner_team_id,
            visibility=record.visibility,
        )
        for n, piece in enumerate(split_text(text))
    ]


def rebuild_chunks(session: Session) -> int:
    """Delete every chunk and chunk every searchable record again. Returns the chunk count.

    Embeddings are left empty; `make index` fills them. The caller commits.
    """
    session.execute(delete(Chunk))
    count = 0
    for model in CHUNKED_MODELS:
        for record in session.scalars(select(model).order_by(model.id)):
            chunks = chunk_record(record)
            session.add_all(chunks)
            count += len(chunks)
    session.flush()
    return count
