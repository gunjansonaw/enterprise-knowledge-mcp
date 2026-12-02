"""Seed NovaTech: truncate every table and load the synthetic company.

    python scripts/seed.py --seed 42

Deterministic: the same --seed always produces the same data. Also writes
eval/canaries.json, mapping each restricted record's source ID to its canary.
"""

import argparse
import json
from pathlib import Path

from clearance.db import SessionLocal
from clearance.knowledge.seed import DEFAULT_SEED, seed_database, table_checksums

CANARIES_FILE = Path(__file__).resolve().parent.parent / "eval" / "canaries.json"


def canaries_json(canaries: dict[str, str]) -> str:
    return json.dumps(canaries, indent=2, sort_keys=True) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    with SessionLocal() as session, session.begin():
        result = seed_database(session, args.seed)
        checksums = table_checksums(session)

    CANARIES_FILE.write_text(canaries_json(result.canaries), encoding="utf-8", newline="\n")

    print(f"Seeded NovaTech with seed {args.seed}:")
    for table, count in result.counts.items():
        print(f"  {table:<16} {count:>4}   {checksums[table]}")
    print(f"  {'access_grants':<16} {'':>4}   {checksums['access_grants']}")
    print(f"Wrote {len(result.canaries)} canaries to eval/canaries.json")


if __name__ == "__main__":
    main()
