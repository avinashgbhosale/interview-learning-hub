"""Evaluation: retrieval metrics, answer metrics, LLM judges and experiments."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .llm import LLM, parse_json
from .rag import RagConfig, RagPipeline
from .text import normalize_answer

GOLDEN_PATH = Path(__file__).resolve().parent.parent / "data" / "golden.json"


# ------------------------------------------------------------ retrieval
def recall_at_k(relevant: list[bool], total_relevant: int) -> float:
    """Share of all relevant items that appear in the results."""
    return sum(relevant) / total_relevant if total_relevant else 0.0


def precision_at_k(relevant: list[bool]) -> float:
    return sum(relevant) / len(relevant) if relevant else 0.0


def hit_rate(relevant: list[bool]) -> float:
    """1 if any result is relevant."""
    return 1.0 if any(relevant) else 0.0


def reciprocal_rank(relevant: list[bool]) -> float:
    """1 / rank of the first relevant result; averaged over queries this is MRR."""
    for rank, is_relevant in enumerate(relevant, 1):
        if is_relevant:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(relevant: list[bool], total_relevant: int) -> float:
    """Discounted gain of the ranking divided by the best possible ranking."""
    dcg = sum(1.0 / math.log2(rank + 1) for rank, r in enumerate(relevant, 1) if r)
    ideal = sum(1.0 / math.log2(rank + 1) for rank in range(1, min(total_relevant, len(relevant)) + 1))
    return dcg / ideal if ideal else 0.0


# --------------------------------------------------------------- answers
def exact_match(prediction: str, reference: str) -> float:
    return float(normalize_answer(prediction) == normalize_answer(reference))


def contains_answer(prediction: str, reference: str) -> float:
    """1 if the normalised reference appears inside the prediction (lenient EM)."""
    return float(normalize_answer(reference) in normalize_answer(prediction))


def token_f1(prediction: str, reference: str) -> float:
    predicted = normalize_answer(prediction).split()
    expected = normalize_answer(reference).split()
    if not predicted or not expected:
        return float(predicted == expected)
    common = sum((Counter(predicted) & Counter(expected)).values())
    if not common:
        return 0.0
    precision, recall = common / len(predicted), common / len(expected)
    return 2 * precision * recall / (precision + recall)


JUDGE_SYSTEM = {
    "faithfulness": (
        "[task:judge] You grade whether an answer is supported by the context. "
        "5 = every claim is directly supported, 3 = partly supported, 1 = contradicted or invented. "
        'Reply with only JSON: {"score": <1-5>, "reason": "<one sentence>"}'
    ),
    "relevance": (
        "[task:judge] You grade whether an answer addresses the question. "
        "5 = direct and complete, 3 = partial or padded, 1 = off topic or a refusal. "
        'Reply with only JSON: {"score": <1-5>, "reason": "<one sentence>"}'
    ),
}


def judge(kind: str, llm: LLM, *, question: str, answer: str, context: str = "") -> dict[str, Any]:
    """Score an answer from 1 to 5 with an LLM; returns score 0 if the reply is unusable."""
    if kind not in JUDGE_SYSTEM:
        raise ValueError(f"unknown judge: {kind}")
    if kind == "faithfulness":
        prompt = f"Context:\n{context}\n\nAnswer: {answer}"
    else:
        prompt = f"Question: {question}\n\nAnswer: {answer}"
    reply = llm.chat(
        [{"role": "system", "content": JUDGE_SYSTEM[kind]}, {"role": "user", "content": prompt}],
        max_tokens=300,
    )
    try:
        data = parse_json(reply)
        score = int(round(float(data["score"])))
        reason = str(data.get("reason", ""))
    except (ValueError, TypeError, KeyError):
        match = re.search(r"\b([1-5])\b", reply)
        if not match:
            return {"score": 0, "reason": f"Unparseable judge reply: {reply[:80]}"}
        score, reason = int(match.group(1)), reply[:200]
    return {"score": max(1, min(5, score)), "reason": reason}


# ----------------------------------------------------------- experiments
def load_golden(path: Path | str = GOLDEN_PATH) -> list[dict[str, Any]]:
    return json.loads(Path(path).read_text())


def _is_relevant(chunk_text: str, doc_id: str, item: dict[str, Any]) -> bool:
    """A chunk is relevant when it comes from the gold document and contains the evidence."""
    if doc_id != item["doc"]:
        return False
    flat = " ".join(chunk_text.lower().split())
    return any(" ".join(e.lower().split()) in flat for e in item.get("evidence", []))


def evaluate_config(
    pipeline: RagPipeline,
    config: RagConfig,
    golden: list[dict[str, Any]],
    llm: LLM | None = None,
    *,
    with_answers: bool = True,
    with_judges: bool = False,
    progress: Callable[[int, int], None] | None = None,
) -> dict[str, Any]:
    """Run every golden question through one configuration and average the metrics."""
    index = pipeline.index(config)
    rows = []
    for number, item in enumerate(golden, 1):
        hits = pipeline.retrieve(item["question"], config, llm)
        relevant = [_is_relevant(h.chunk.text, h.chunk.doc_id, item) for h in hits]
        # Chunking decides how many chunks hold the evidence, so count them in this index.
        total_relevant = sum(_is_relevant(c.text, c.doc_id, item) for c in index.chunks)
        row: dict[str, Any] = {
            "id": item["id"],
            "question": item["question"],
            "reference": item["answer"],
            "retrieved": [h.chunk.id for h in hits],
            "evidence_chunks": total_relevant,
            "hit": hit_rate(relevant),
            "recall": recall_at_k(relevant, total_relevant),
            "precision": precision_at_k(relevant),
            "mrr": reciprocal_rank(relevant),
            "ndcg": ndcg_at_k(relevant, total_relevant),
        }
        if with_answers and llm is not None:
            answer = pipeline.answer(item["question"], config, llm)
            text = re.sub(r"\s*\[\d+(?:\s*,\s*\d+)*\]", "", answer["answer"])
            row.update(
                answer=answer["answer"],
                exact_match=exact_match(text, item["answer"]),
                contains=contains_answer(text, item["answer"]),
                f1=token_f1(text, item["answer"]),
            )
            if with_judges:
                context = "\n".join(h["text"] for h in answer["hits"])
                faith = judge("faithfulness", llm, question=item["question"], answer=text, context=context)
                relevance = judge("relevance", llm, question=item["question"], answer=text)
                row.update(
                    faithfulness=faith["score"],
                    faithfulness_reason=faith["reason"],
                    relevance=relevance["score"],
                    relevance_reason=relevance["reason"],
                )
        rows.append(row)
        if progress:
            progress(number, len(golden))

    metric_names = [
        "hit", "recall", "precision", "mrr", "ndcg", "exact_match", "contains", "f1", "faithfulness", "relevance",
    ]  # fmt: skip
    metrics = {}
    for name in metric_names:
        values = [r[name] for r in rows if name in r and (name not in ("faithfulness", "relevance") or r[name])]
        if values:
            metrics[name] = round(sum(values) / len(values), 4)
    return {
        "name": config.label(),
        "config": config.as_dict(),
        "index": index.stats(),
        "metrics": metrics,
        "rows": rows,
        "questions": len(rows),
        "model": f"{llm.provider}/{llm.model}" if llm else None,
    }


def run_experiment(
    pipeline: RagPipeline,
    configs: list[RagConfig],
    golden: list[dict[str, Any]] | None = None,
    llm: LLM | None = None,
    **options: Any,
) -> list[dict[str, Any]]:
    golden = golden if golden is not None else load_golden()
    return [evaluate_config(pipeline, config, golden, llm, **options) for config in configs]
