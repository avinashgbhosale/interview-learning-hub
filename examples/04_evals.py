"""Compare RAG configurations on the golden dataset.

Run:  python examples/04_evals.py
With a real model this makes about 3 calls per question per configuration;
set EVAL_LIMIT=5 to try it cheaply.
"""

import os

from learning_hub.ai import evals
from learning_hub.ai.llm import get_llm
from learning_hub.ai.rag import RagConfig, RagPipeline

# Metrics on a toy ranking: the relevant chunk came back second of four.
ranking = [False, True, False, False]
print("Toy ranking [miss, HIT, miss, miss]:")
print(
    f"  recall@4 = {evals.recall_at_k(ranking, 1):.2f}   MRR = {evals.reciprocal_rank(ranking):.2f}   "
    f"nDCG = {evals.ndcg_at_k(ranking, 1):.2f}"
)
print(f"  token F1('due in 15 days', '15 days') = {evals.token_f1('due in 15 days', '15 days'):.2f}\n")

llm = get_llm()
golden = evals.load_golden()[: int(os.environ.get("EVAL_LIMIT", "20"))]
configs = [
    RagConfig(mode="hybrid"),
    RagConfig(mode="dense"),
    RagConfig(mode="bm25"),
    RagConfig(mode="hybrid", reranker="overlap"),
    RagConfig(chunker="fixed", chunk_size=150, chunk_overlap=0, mode="dense", top_k=2),
]
results = evals.run_experiment(RagPipeline(), configs, golden, llm, with_judges=True)

columns = ["recall", "mrr", "ndcg", "contains", "f1", "faithfulness", "relevance"]
print(f"Model: {llm.provider}/{llm.model}, {len(golden)} questions")
print(f"{'configuration':38}" + "".join(f"{c:>13}" for c in columns))
for result in results:
    print(f"{result['name']:38}" + "".join(f"{result['metrics'].get(c, float('nan')):13.3f}" for c in columns))

worst = min(results, key=lambda r: r["metrics"]["recall"])
misses = [row for row in worst["rows"] if not row["hit"]]
print(f"\nQuestions where '{worst['name']}' missed the evidence: {len(misses)}")
for row in misses[:3]:
    print(f"  - {row['question']}")
