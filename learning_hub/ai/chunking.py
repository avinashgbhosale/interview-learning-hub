"""Ways to split a document into retrievable chunks."""

from __future__ import annotations

from dataclasses import dataclass

from .text import sentences

STRATEGIES = ("fixed", "recursive", "sentence")
SEPARATORS = ["\n\n", "\n", ". ", " "]


@dataclass(frozen=True)
class Chunk:
    id: str
    doc_id: str
    index: int
    text: str

    def as_dict(self) -> dict[str, object]:
        return {"id": self.id, "doc_id": self.doc_id, "index": self.index, "text": self.text}


def fixed_chunks(text: str, size: int, overlap: int) -> list[str]:
    """Slide a window of ``size`` characters, stepping ``size - overlap``."""
    step = size - overlap
    return [text[i : i + size] for i in range(0, max(len(text) - overlap, 1), step)]


def _split_recursive(text: str, size: int, separators: list[str]) -> list[str]:
    if len(text) <= size:
        return [text]
    if not separators:
        return [text[i : i + size] for i in range(0, len(text), size)]
    separator, rest = separators[0], separators[1:]
    pieces = text.split(separator)
    if len(pieces) == 1:
        return _split_recursive(text, size, rest)
    out: list[str] = []
    for i, piece in enumerate(pieces):
        piece = piece + (separator if i < len(pieces) - 1 else "")
        out.extend(_split_recursive(piece, size, rest) if len(piece) > size else [piece])
    return out


def _pack(pieces: list[str], size: int, overlap: int) -> list[str]:
    """Greedily merge small pieces up to ``size``, carrying ``overlap`` characters of tail."""
    chunks: list[str] = []
    current: list[str] = []
    length = 0
    for piece in pieces:
        if current and length + len(piece) > size:
            chunks.append("".join(current))
            tail: list[str] = []
            tail_length = 0
            for previous in reversed(current):
                if tail_length + len(previous) > overlap:
                    break
                tail.insert(0, previous)
                tail_length += len(previous)
            current, length = tail, tail_length
        current.append(piece)
        length += len(piece)
    if current:
        chunks.append("".join(current))
    return chunks


def recursive_chunks(text: str, size: int, overlap: int) -> list[str]:
    """Split on paragraphs, then lines, then sentences, then words, and re-pack."""
    return _pack(_split_recursive(text, size, SEPARATORS), size, overlap)


def sentence_chunks(text: str, size: int, overlap: int) -> list[str]:
    """Pack whole sentences, so no chunk starts or ends mid-sentence."""
    return _pack([s + " " for s in sentences(text)], size, overlap)


def chunk_text(text: str, strategy: str = "recursive", size: int = 500, overlap: int = 50) -> list[str]:
    if strategy not in STRATEGIES:
        raise ValueError(f"strategy must be one of {STRATEGIES}")
    if size < 50:
        raise ValueError("size must be at least 50 characters")
    if not 0 <= overlap < size:
        raise ValueError("overlap must be between 0 and size - 1")
    splitter = {"fixed": fixed_chunks, "recursive": recursive_chunks, "sentence": sentence_chunks}[strategy]
    return [c.strip() for c in splitter(text, size, overlap) if c.strip()]


def chunk_document(
    doc_id: str, text: str, strategy: str = "recursive", size: int = 500, overlap: int = 50
) -> list[Chunk]:
    return [
        Chunk(id=f"{doc_id}#{i}", doc_id=doc_id, index=i, text=piece)
        for i, piece in enumerate(chunk_text(text, strategy, size, overlap))
    ]
