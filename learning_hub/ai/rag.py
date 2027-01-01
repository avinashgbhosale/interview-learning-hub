"""The RAG pipeline: load, chunk, embed, retrieve, rerank, answer with citations."""

from __future__ import annotations

import hashlib
import re
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .chunking import Chunk, chunk_document
from .embeddings import Embedder, get_embedder
from .llm import LLM
from .retrieval import Hit, Retriever, VectorStore, rerank

CORPUS_DIR = Path(__file__).resolve().parent.parent / "data" / "corpus"
SUPPORTED = {".txt", ".md", ".pdf"}

ANSWER_SYSTEM = (
    "[task:rag] You answer questions using only the numbered context passages. "
    "Cite the passages you used like [1] or [2] right after the sentence they support. "
    "If the context does not contain the answer, say you don't know. Be concise."
)


@dataclass(frozen=True)
class RagConfig:
    chunker: str = "recursive"
    chunk_size: int = 500
    chunk_overlap: int = 50
    embedder: str = "local"
    mode: str = "hybrid"
    top_k: int = 4
    candidates: int = 20
    reranker: str = "none"

    def index_key(self) -> tuple[Any, ...]:
        """Settings that change what is stored; the rest only affect a query."""
        return (self.chunker, self.chunk_size, self.chunk_overlap, self.embedder)

    def label(self) -> str:
        rerank_part = f"+{self.reranker}" if self.reranker != "none" else ""
        return f"{self.chunker}-{self.chunk_size}/{self.chunk_overlap} {self.mode}{rerank_part} k={self.top_k}"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    text: str
    source: str = "sample"

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "source": self.source, "characters": len(self.text)}


def read_file(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"unsupported file type: {suffix or path.name}")
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return "\n\n".join((page.extract_text() or "").strip() for page in reader.pages).strip()
    return path.read_text(encoding="utf-8", errors="replace")


def _title(doc_id: str, text: str) -> str:
    match = re.search(r"^#\s+(.+)$", text, re.M)
    return match.group(1).strip() if match else doc_id


def load_documents(directory: Path | str = CORPUS_DIR, source: str = "sample") -> list[Document]:
    documents = []
    for path in sorted(Path(directory).glob("*")):
        if path.suffix.lower() in SUPPORTED:
            text = read_file(path)
            if text.strip():
                documents.append(Document(path.name, _title(path.name, text), text, source))
    return documents


class Index:
    """Chunks, vectors and retrievers for one set of indexing settings."""

    def __init__(self, documents: list[Document], config: RagConfig, embedder: Embedder | None = None):
        self.config = config
        self.titles = {d.id: d.title for d in documents}
        self.chunks: list[Chunk] = []
        for document in documents:
            self.chunks.extend(
                chunk_document(document.id, document.text, config.chunker, config.chunk_size, config.chunk_overlap)
            )
        self.embedder = embedder or get_embedder(config.embedder)
        texts = [c.text for c in self.chunks]
        self.embedder.fit(texts)
        self.store = VectorStore(self.chunks, self.embedder.embed_documents(texts))
        self.retriever = Retriever(self.store, self.embedder)

    def stats(self) -> dict[str, Any]:
        lengths = [len(c.text) for c in self.chunks]
        return {
            "documents": len(self.titles),
            "chunks": len(self.chunks),
            "avg_chunk_chars": round(sum(lengths) / len(lengths)) if lengths else 0,
            "max_chunk_chars": max(lengths, default=0),
            "embedder": self.embedder.name,
            "dimensions": int(self.store.vectors.shape[1]) if len(self.chunks) else 0,
        }


def build_prompt(question: str, hits: list[Hit], titles: dict[str, str]) -> list[dict[str, str]]:
    context = "\n".join(
        f"[{i}] ({titles.get(h.chunk.doc_id, h.chunk.doc_id)})\n{h.chunk.text}\n" for i, h in enumerate(hits, 1)
    )
    return [
        {"role": "system", "content": ANSWER_SYSTEM},
        {"role": "user", "content": f"Context:\n{context}\nQuestion: {question}"},
    ]


def cited_numbers(answer: str, count: int) -> list[int]:
    found = []
    for group in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", answer):
        for number in re.split(r"\s*,\s*", group):
            n = int(number)
            if 1 <= n <= count and n not in found:
                found.append(n)
    return found


class RagPipeline:
    """Holds the documents and caches one index per indexing configuration."""

    def __init__(self, documents: list[Document] | None = None):
        self._documents = list(documents) if documents is not None else load_documents()
        self._indexes: dict[tuple[Any, ...], Index] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------ documents
    @property
    def documents(self) -> list[Document]:
        return list(self._documents)

    def add_document(self, name: str, text: str, source: str = "upload") -> Document:
        if not text.strip():
            raise ValueError("the document is empty")
        name = re.sub(r"[^\w.\- ]", "_", Path(name).name) or "document.txt"
        with self._lock:
            existing = {d.id for d in self._documents}
            if name in existing:
                stem, suffix = Path(name).stem, Path(name).suffix
                digest = hashlib.sha1(text.encode()).hexdigest()[:6]
                name = f"{stem}-{digest}{suffix}"
            if name in existing:
                raise ValueError("this document is already loaded")
            document = Document(name, _title(name, text), text, source)
            self._documents.append(document)
            self._indexes.clear()
        return document

    def remove_document(self, doc_id: str) -> bool:
        with self._lock:
            kept = [d for d in self._documents if d.id != doc_id]
            removed = len(kept) != len(self._documents)
            if removed:
                self._documents = kept
                self._indexes.clear()
        return removed

    # ---------------------------------------------------------------- query
    def index(self, config: RagConfig) -> Index:
        key = config.index_key()
        with self._lock:
            cached = self._indexes.get(key)
            documents = list(self._documents)
        if cached is not None:
            return cached
        built = Index(documents, config)
        with self._lock:
            # Another document may have arrived while building; only cache a current index.
            if documents == self._documents:
                self._indexes[key] = built
        return built

    def retrieve(self, question: str, config: RagConfig, llm: LLM | None = None) -> list[Hit]:
        index = self.index(config)
        hits = index.retriever.search(question, config.mode, config.top_k, config.candidates)
        hits = rerank(question, hits, config.reranker, llm)
        return hits[: config.top_k]

    def answer(self, question: str, config: RagConfig, llm: LLM) -> dict[str, Any]:
        index = self.index(config)
        hits = self.retrieve(question, config, llm)
        if not hits:
            return {
                "question": question,
                "answer": "I don't know based on the provided documents.",
                "citations": [],
                "hits": [],
                "config": config.as_dict(),
                "index": index.stats(),
                "model": f"{llm.provider}/{llm.model}",
            }
        answer = llm.chat(build_prompt(question, hits, index.titles), max_tokens=600)
        cited = cited_numbers(answer, len(hits))
        return {
            "question": question,
            "answer": answer,
            "citations": [
                {"number": n, "doc_id": hits[n - 1].chunk.doc_id, "title": index.titles[hits[n - 1].chunk.doc_id]}
                for n in cited
            ],
            "hits": [
                {**h.as_dict(), "number": i, "title": index.titles[h.chunk.doc_id], "cited": i in cited}
                for i, h in enumerate(hits, 1)
            ],
            "config": config.as_dict(),
            "index": index.stats(),
            "model": f"{llm.provider}/{llm.model}",
        }
