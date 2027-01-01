"""Text embedders: a local one that needs nothing, and a remote one.

``LocalEmbedder`` hashes words and word pairs into a fixed number of buckets,
weights them by inverse document frequency learned from the corpus and
L2-normalises. It is a sparse-lexical model squeezed into a dense vector: no
semantics, but fast, deterministic and good enough to show how the pipeline
behaves. ``RemoteEmbedder`` calls an OpenAI-compatible ``/embeddings`` endpoint
for real semantic vectors.
"""

from __future__ import annotations

import hashlib
import math
import os
from collections import Counter
from typing import Protocol

import httpx
import numpy as np

from .llm import NVIDIA_BASE_URL, OPENAI_BASE_URL, LLMError
from .text import terms

NVIDIA_EMBED_MODEL = "nvidia/nemotron-3.5-embed-8b"
OPENAI_EMBED_MODEL = "text-embedding-3-small"


class Embedder(Protocol):
    name: str

    def fit(self, texts: list[str]) -> None: ...
    def embed_documents(self, texts: list[str]) -> np.ndarray: ...
    def embed_query(self, text: str) -> np.ndarray: ...


def _bucket(feature: str, dim: int) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
    value = int.from_bytes(digest, "big")
    return value % dim, 1.0 if (value >> 63) & 1 else -1.0


def _normalise(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=-1, keepdims=True)
    return matrix / np.where(norms == 0, 1.0, norms)


class LocalEmbedder:
    def __init__(self, dim: int = 512):
        self.dim = dim
        self.name = f"local-hash-{dim}"
        self._idf: dict[str, float] = {}
        self._default_idf = 1.0

    @staticmethod
    def _features(text: str) -> list[str]:
        words = terms(text)
        return words + [f"{a}_{b}" for a, b in zip(words, words[1:], strict=False)]

    def fit(self, texts: list[str]) -> None:
        document_frequency: Counter[str] = Counter()
        for text in texts:
            document_frequency.update(set(self._features(text)))
        total = len(texts)
        self._idf = {f: math.log((1 + total) / (1 + df)) + 1 for f, df in document_frequency.items()}
        self._default_idf = math.log(1 + total) + 1

    def _vector(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dim, dtype=np.float32)
        for feature, count in Counter(self._features(text)).items():
            index, sign = _bucket(feature, self.dim)
            weight = (1 + math.log(count)) * self._idf.get(feature, self._default_idf)
            vector[index] += sign * weight
        return vector

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return _normalise(np.stack([self._vector(t) for t in texts]))

    def embed_query(self, text: str) -> np.ndarray:
        return _normalise(self._vector(text))


class RemoteEmbedder:
    """Embeddings from an OpenAI-compatible endpoint, batched."""

    def __init__(self, base_url: str, api_key: str, model: str, *, asymmetric: bool = False, batch_size: int = 32):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.name = model
        # NVIDIA retrieval models embed queries and passages differently.
        self.asymmetric = asymmetric
        self.batch_size = batch_size

    def fit(self, texts: list[str]) -> None:
        return None

    def _embed(self, texts: list[str], input_type: str) -> np.ndarray:
        rows: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            body: dict[str, object] = {
                "model": self.model,
                "input": texts[start : start + self.batch_size],
                "encoding_format": "float",
            }
            if self.asymmetric:
                body["input_type"] = input_type
                body["truncate"] = "END"
            try:
                response = httpx.post(
                    f"{self.base_url}/embeddings",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=body,
                    timeout=120,
                )
            except httpx.HTTPError as exc:
                raise LLMError(f"embedding request failed: {type(exc).__name__}: {exc}") from exc
            if response.status_code != 200:
                raise LLMError(
                    f"embedding request for {self.model} failed: HTTP {response.status_code}: {response.text[:300]}"
                )
            data = sorted(response.json()["data"], key=lambda item: item["index"])
            rows.extend(item["embedding"] for item in data)
        return _normalise(np.asarray(rows, dtype=np.float32))

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts, "passage")

    def embed_query(self, text: str) -> np.ndarray:
        return self._embed([text], "query")[0]


def available_embedders() -> list[dict[str, object]]:
    return [
        {"id": "local", "label": "Local hashing TF-IDF (offline)", "configured": True},
        {
            "id": "nvidia",
            "label": "NVIDIA embeddings",
            "configured": bool(os.environ.get("NVIDIA_API_KEY")),
            "model": os.environ.get("NVIDIA_EMBED_MODEL") or NVIDIA_EMBED_MODEL,
        },
        {
            "id": "openai",
            "label": "OpenAI-compatible embeddings",
            "configured": bool(os.environ.get("OPENAI_API_KEY")),
            "model": os.environ.get("OPENAI_EMBED_MODEL") or OPENAI_EMBED_MODEL,
        },
    ]


def get_embedder(kind: str = "local") -> Embedder:
    if kind == "local":
        return LocalEmbedder()
    if kind == "nvidia":
        key = os.environ.get("NVIDIA_API_KEY")
        if not key:
            raise LLMError("NVIDIA_API_KEY is not set")
        return RemoteEmbedder(
            os.environ.get("NVIDIA_BASE_URL", NVIDIA_BASE_URL),
            key,
            os.environ.get("NVIDIA_EMBED_MODEL") or NVIDIA_EMBED_MODEL,
            asymmetric=True,
        )
    if kind == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        return RemoteEmbedder(
            os.environ.get("OPENAI_BASE_URL", OPENAI_BASE_URL),
            key,
            os.environ.get("OPENAI_EMBED_MODEL") or OPENAI_EMBED_MODEL,
        )
    raise LLMError(f"unknown embedder: {kind}")
