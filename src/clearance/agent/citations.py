"""Citation checker. TODO (Week 12).

Every factual sentence must carry a citation, and every cited source ID must be one the
tools actually returned to this caller in this session. Flag everything else.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CitationReport:
    cited_sentences: int
    uncited_sentences: list[str]
    unknown_sources: list[str]


def check(answer_blocks: list[dict], returned_source_ids: set[str]) -> CitationReport:
    """Check an answer's text blocks against the sources returned in this session."""
    raise NotImplementedError("Week 12: citation checker not implemented yet")
