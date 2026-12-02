"""Embeddings: one interface, chosen with `EMBEDDER=voyage|local|fake`.

Documents and queries are embedded differently (Voyage prepends a different instruction to
each), so the interface has a method for each. Every embedder returns unit-length vectors of
`EMBEDDING_DIM` floats, the width of `chunks.embedding`.
"""

import hashlib
import math
import random
import re
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence

import httpx

from clearance.config import EMBEDDING_DIM, settings


class EmbeddingError(RuntimeError):
    """An embedding provider failed or returned something unusable."""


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


VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"
_RETRYABLE = {429, 500, 502, 503, 504}


class VoyageEmbedder(Embedder):
    """Voyage's hosted `voyage-4-lite`, over plain HTTP.

    Batches stay well under Voyage's limits (1,000 inputs and 1M tokens a request). Rate
    limits (429) and server errors are retried with exponential backoff and jitter; any other
    error fails at once. The API key goes only in the Authorization header, never in an error.
    """

    name = "voyage"
    model = "voyage-4-lite"

    def __init__(
        self,
        api_key: str | None,
        *,
        client: httpx.Client | None = None,
        max_attempts: int = 5,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not api_key:
            raise ValueError("EMBEDDER=voyage needs VOYAGE_API_KEY in .env")
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._client = client or httpx.Client(timeout=60.0)
        self._max_attempts = max_attempts
        self._sleep = sleep

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            vectors.extend(self._embed(list(texts[start : start + self.batch_size]), "document"))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "query")[0]

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        payload = {
            "input": texts,
            "model": self.model,
            "input_type": input_type,
            "output_dimension": EMBEDDING_DIM,
            "output_dtype": "float",
        }
        problem = ""
        for attempt in range(1, self._max_attempts + 1):
            try:
                response = self._client.post(VOYAGE_URL, json=payload, headers=self._headers)
            except httpx.TransportError as exc:
                problem = f"network error ({type(exc).__name__})"
            else:
                if response.status_code == 200:
                    return self._vectors(response, len(texts))
                problem = f"HTTP {response.status_code}: {_detail(response)}"
                if response.status_code not in _RETRYABLE:
                    raise EmbeddingError(f"Voyage rejected the request, {problem}")
            if attempt < self._max_attempts:
                self._sleep(min(60.0, 2.0**attempt) * random.uniform(0.5, 1.0))
        raise EmbeddingError(f"Voyage failed {self._max_attempts} times, last {problem}")

    @staticmethod
    def _vectors(response: httpx.Response, expected: int) -> list[list[float]]:
        data = sorted(response.json()["data"], key=lambda item: item["index"])
        vectors = [item["embedding"] for item in data]
        if len(vectors) != expected or any(len(v) != EMBEDDING_DIM for v in vectors):
            raise EmbeddingError(
                f"Voyage returned {len(vectors)} vectors for {expected} texts, "
                f"or vectors not {EMBEDDING_DIM} wide"
            )
        return vectors


def _detail(response: httpx.Response) -> str:
    try:
        detail = str(response.json().get("detail", ""))
    except ValueError:
        detail = response.text
    return detail[:200] or response.reason_phrase


class LocalEmbedder(Embedder):
    """Voyage's open-weight `voyage-4-nano` (Apache-2.0), run on this machine.

    Needs the optional extra: `pip install -e ".[local]"`. The model downloads from Hugging
    Face on first use. Its repository ships custom model code, which `trust_remote_code` runs.
    Nothing is imported or loaded until the first text is embedded.
    """

    name = "local"
    model_id = "voyageai/voyage-4-nano"
    batch_size = 32

    def __init__(self) -> None:
        self._model = None

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._load().encode_document(
            list(texts), batch_size=self.batch_size, normalize_embeddings=True
        )
        return [[float(x) for x in vector] for vector in vectors]

    def embed_query(self, text: str) -> list[float]:
        vector = self._load().encode_query([text], normalize_embeddings=True)[0]
        return [float(x) for x in vector]

    def _load(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise EmbeddingError('EMBEDDER=local needs: pip install -e ".[local]"') from exc
            self._model = SentenceTransformer(
                self.model_id, trust_remote_code=True, truncate_dim=EMBEDDING_DIM
            )
        return self._model


def get_embedder(choice: str | None = None) -> Embedder:
    """The embedder named by `choice`, or by the EMBEDDER setting."""
    choice = choice or settings.embedder
    if choice == "voyage":
        return VoyageEmbedder(settings.voyage_api_key)
    if choice == "local":
        return LocalEmbedder()
    if choice == "fake":
        return FakeEmbedder()
    raise ValueError(f"unknown embedder {choice!r}: use voyage, local or fake")
