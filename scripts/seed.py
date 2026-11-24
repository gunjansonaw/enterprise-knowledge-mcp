"""Seed NovaTech (Weeks 1-2). Deterministic: the same --seed always produces the same data."""

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    raise SystemExit(f"Not built yet (seed={args.seed}): see docs/ROADMAP.md, Weeks 1-2.")


if __name__ == "__main__":
    main()
