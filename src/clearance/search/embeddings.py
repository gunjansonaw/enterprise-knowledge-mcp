"""Embeddings: one interface, chosen with `EMBEDDER=voyage|local|fake`.

Documents and queries are embedded differently (Voyage prepends a different instruction to
each), so the interface has a method for each. Every embedder returns unit-length vectors of
`EMBEDDING_DIM` floats, the width of `chunks.embedding`.
"""

import hashlib
import math
import re
from abc import ABC, abstractmethod
from collections.abc import Sequence

from clearance.config import EMBEDDING_DIM


class Embedder(ABC):
    """Turns text into vectors. The index and the query must use the same embedder."""

    name: str
    batch_size: int = 128

    @abstractmethod
    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector per text, in order."""

    @abstractmethod
    def embed_query(self, text: str) -> list[float]: ...


_WORD = re.compile(r"\w+")


class FakeEmbedder(Embedder):
    """Deterministic, offline embeddings for tests: hashed bag of words.

    Each lowercase word adds +1 or -1 to one of `EMBEDDING_DIM` buckets, picked by a stable
    hash; the vector is then scaled to unit length. Texts sharing words point the same way,
    so cosine search behaves sensibly on test data without a model or the network.
    """

    name = "fake"

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    @staticmethod
    def _embed(text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIM
        for word in _WORD.findall(text.lower()) or ["<empty>"]:
            digest = hashlib.blake2b(word.encode(), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "big") % EMBEDDING_DIM
            vector[bucket] += 1.0 if digest[4] & 1 else -1.0
        norm = math.sqrt(sum(x * x for x in vector))
        if norm == 0:  # every word cancelled out; any fixed unit vector will do
            vector[0], norm = 1.0, 1.0
        return [x / norm for x in vector]
