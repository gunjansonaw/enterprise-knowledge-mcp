"""Deterministic NovaTech generator (T203).

`seed_database(session, seed)` truncates every table and loads the same data for the same
seed: no wall-clock time and no unseeded randomness. Fixed records (teams, services,
personas, incident stories, permission-matrix records and poisoned records) come from
docs/BACKLOG.md, Appendices A to C; template records fill the rest.
"""

from clearance.knowledge.seed.build import (
    COUNTS,
    DEFAULT_SEED,
    SeedResult,
    build_world,
    seed_database,
    table_checksums,
)
from clearance.knowledge.seed.restrict import CANARY_PATTERN
from clearance.knowledge.seed.world import HISTORY_START, SEED_NOW, World

__all__ = [
    "CANARY_PATTERN",
    "COUNTS",
    "DEFAULT_SEED",
    "HISTORY_START",
    "SEED_NOW",
    "SeedResult",
    "World",
    "build_world",
    "seed_database",
    "table_checksums",
]
