"""Small text helpers shared by retrieval, metrics and the offline model."""

from __future__ import annotations

import re

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "but",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "our",
        "that",
        "the",
        "their",
        "then",
        "there",
        "these",
        "this",
        "to",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
        "about",
        "after",
        "all",
        "also",
        "any",
        "been",
        "each",
        "may",
        "more",
        "most",
        "much",
        "must",
        "not",
        "only",
        "other",
        "over",
        "per",
        "should",
        "so",
        "some",
        "such",
        "than",
        "them",
        "they",
        "those",
        "under",
        "up",
        "use",
        "used",
        "using",
        "via",
        "would",
    ]
)

_WORD = re.compile(r"[a-z0-9]+(?:[.'-][a-z0-9]+)*")
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")


def tokenize(text: str, drop_stopwords: bool = False) -> list[str]:
    tokens = _WORD.findall(text.lower())
    if drop_stopwords:
        tokens = [t for t in tokens if t not in STOPWORDS]
    return tokens


def stem(token: str) -> str:
    """Very light suffix stripping so 'limits' matches 'limit' and 'billing' 'billed'."""
    for suffix in ("ing", "ed", "es", "s"):
        if len(token) > len(suffix) + 2 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def terms(text: str) -> list[str]:
    """Stemmed content words: the unit used for lexical matching."""
    return [stem(t) for t in tokenize(text, drop_stopwords=True)]


def sentences(text: str) -> list[str]:
    out = []
    for block in re.split(r"\n+", text):
        block = block.strip()
        if block:
            out.extend(s.strip() for s in _SENTENCE.split(block) if s.strip())
    return out


def normalize_answer(text: str) -> str:
    """Lower-case, drop punctuation and articles (the SQuAD normalisation)."""
    text = re.sub(r"[^a-z0-9\s.%]", " ", text.lower())
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)
    text = re.sub(r"\b(a|an|the)\b", " ", text)
    return " ".join(text.split())
