"""Sparse, dense and hybrid retrieval plus reranking."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

import numpy as np

from .chunking import Chunk
from .embeddings import Embedder
from .llm import LLM, parse_json
from .text import terms

MODES = ("dense", "bm25", "hybrid")
RERANKERS = ("none", "overlap", "llm")


@dataclass
class Hit:
    chunk: Chunk
    score: float
    rank: int
    sources: dict[str, int]  # retriever name -> rank it gave this chunk

    def as_dict(self) -> dict[str, object]:
        return {**self.chunk.as_dict(), "score": round(self.score, 4), "rank": self.rank, "sources": self.sources}


class BM25:
    """Okapi BM25 over stemmed content words."""

    def __init__(self, texts: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = [Counter(terms(t)) for t in texts]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.average = sum(self.lengths) / len(self.lengths) if self.lengths else 0.0
        frequency: Counter[str] = Counter()
        for doc in self.docs:
            frequency.update(doc.keys())
        total = len(self.docs)
        self.idf = {t: math.log(1 + (total - df + 0.5) / (df + 0.5)) for t, df in frequency.items()}

    def scores(self, query: str) -> np.ndarray:
        scores = np.zeros(len(self.docs), dtype=np.float32)
        for term in set(terms(query)):
            idf = self.idf.get(term)
            if idf is None:
                continue
            for i, doc in enumerate(self.docs):
                tf = doc.get(term, 0)
                if tf:
                    norm = 1 - self.b + self.b * self.lengths[i] / (self.average or 1)
                    scores[i] += idf * tf * (self.k1 + 1) / (tf + self.k1 * norm)
        return scores


class VectorStore:
    """Chunk vectors in one matrix; cosine similarity is a dot product of unit rows."""

    def __init__(self, chunks: list[Chunk], vectors: np.ndarray):
        if len(chunks) != len(vectors):
            raise ValueError("one vector per chunk is required")
        self.chunks = chunks
        self.vectors = vectors

    def scores(self, query_vector: np.ndarray) -> np.ndarray:
        if not len(self.chunks):
            return np.zeros(0, dtype=np.float32)
        return self.vectors @ query_vector

    def save(self, path: str) -> None:
        np.savez_compressed(
            path,
            vectors=self.vectors,
            ids=np.array([c.id for c in self.chunks]),
            doc_ids=np.array([c.doc_id for c in self.chunks]),
            indexes=np.array([c.index for c in self.chunks]),
            texts=np.array([c.text for c in self.chunks]),
        )

    @classmethod
    def load(cls, path: str) -> VectorStore:
        data = np.load(path, allow_pickle=False)
        chunks = [
            Chunk(id=str(i), doc_id=str(d), index=int(n), text=str(t))
            for i, d, n, t in zip(data["ids"], data["doc_ids"], data["indexes"], data["texts"], strict=True)
        ]
        return cls(chunks, data["vectors"])


def _top(scores: np.ndarray, k: int) -> list[int]:
    order = np.argsort(-scores, kind="stable")[:k]
    return [int(i) for i in order if scores[i] > 0]


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = 60) -> list[tuple[int, float]]:
    """Merge ranked lists by summing 1 / (k + rank); needs no score calibration."""
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, index in enumerate(ranking, 1):
            fused[index] = fused.get(index, 0.0) + 1.0 / (k + rank)
    return sorted(fused.items(), key=lambda item: (-item[1], item[0]))


class Retriever:
    def __init__(self, store: VectorStore, embedder: Embedder):
        self.store = store
        self.embedder = embedder
        self.bm25 = BM25([c.text for c in store.chunks])

    def search(self, query: str, mode: str = "hybrid", top_k: int = 5, candidates: int = 20) -> list[Hit]:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        candidates = max(candidates, top_k)
        rankings: dict[str, list[int]] = {}
        raw: dict[str, np.ndarray] = {}
        if mode in ("dense", "hybrid"):
            raw["dense"] = self.store.scores(self.embedder.embed_query(query))
            rankings["dense"] = _top(raw["dense"], candidates)
        if mode in ("bm25", "hybrid"):
            raw["bm25"] = self.bm25.scores(query)
            rankings["bm25"] = _top(raw["bm25"], candidates)

        if mode == "hybrid":
            merged = reciprocal_rank_fusion(list(rankings.values()))
        else:
            merged = [(i, float(raw[mode][i])) for i in rankings[mode]]
        hits = []
        for rank, (index, score) in enumerate(merged[:candidates], 1):
            sources = {name: r.index(index) + 1 for name, r in rankings.items() if index in r}
            hits.append(Hit(self.store.chunks[index], score, rank, sources))
        return hits


def overlap_rerank(query: str, hits: list[Hit]) -> list[Hit]:
    """Score each candidate by how many distinct query terms it covers, then by density."""
    query_terms = set(terms(query))
    if not query_terms:
        return hits

    def score(hit: Hit) -> float:
        tokens = terms(hit.chunk.text)
        coverage = len(query_terms & set(tokens)) / len(query_terms)
        density = sum(t in query_terms for t in tokens) / (len(tokens) or 1)
        return coverage + 0.25 * density

    ranked = sorted(hits, key=lambda h: (-score(h), h.rank))
    return [Hit(h.chunk, score(h), i, h.sources) for i, h in enumerate(ranked, 1)]


def llm_rerank(query: str, hits: list[Hit], llm: LLM) -> list[Hit]:
    """Ask the model to order the candidates; unknown or missing ids keep their place."""
    if len(hits) < 2:
        return hits
    passages = "\n".join(f"[{i}]\n{h.chunk.text}" for i, h in enumerate(hits, 1))
    reply = llm.chat(
        [
            {
                "role": "system",
                "content": (
                    "[task:rerank] You rank passages by how well they answer a question. "
                    "Reply with only a JSON array of passage numbers, best first."
                ),
            },
            {"role": "user", "content": f"Question: {query}\n\nPassages:\n{passages}"},
        ],
        max_tokens=400,
    )
    try:
        order = [int(n) for n in parse_json(reply)]
    except (ValueError, TypeError):
        return hits
    seen: list[int] = []
    for number in order:
        if 1 <= number <= len(hits) and number not in seen:
            seen.append(number)
    seen.extend(n for n in range(1, len(hits) + 1) if n not in seen)
    return [Hit(hits[n - 1].chunk, 1.0 / rank, rank, hits[n - 1].sources) for rank, n in enumerate(seen, 1)]


def rerank(query: str, hits: list[Hit], method: str = "none", llm: LLM | None = None) -> list[Hit]:
    if method not in RERANKERS:
        raise ValueError(f"reranker must be one of {RERANKERS}")
    if method == "overlap":
        return overlap_rerank(query, hits)
    if method == "llm":
        if llm is None:
            raise ValueError("the llm reranker needs a model")
        return llm_rerank(query, hits, llm)
    return hits
