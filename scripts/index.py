"""Build the search index: chunk every record, then build BM25 postings and embeddings.

    python scripts/index.py                 # the embedder EMBEDDER names
    python scripts/index.py --embedder fake

Run it after `make seed`, and again after changing EMBEDDER: the index and the queries must
use the same embedder. Everything happens in one transaction, so a failure leaves the
previous index in place.
"""

import argparse

from clearance.db import SessionLocal
from clearance.search.embeddings import get_embedder
from clearance.search.indexing import build_index


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--embedder", choices=["voyage", "local", "fake"])
    args = parser.parse_args()

    embedder = get_embedder(args.embedder)
    print(f"Indexing with the {embedder.name} embedder")
    with SessionLocal() as session, session.begin():
        result = build_index(session, embedder, progress=lambda n: print(f"  embedded {n}"))
    print(
        f"Indexed {result.chunks} chunks: {result.postings} BM25 postings, "
        f"{result.embedded} embeddings"
    )


if __name__ == "__main__":
    main()
