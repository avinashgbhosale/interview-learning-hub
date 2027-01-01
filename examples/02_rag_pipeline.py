"""Build a RAG pipeline step by step and watch what each stage produces.

Run:  python examples/02_rag_pipeline.py
Uses NVIDIA or an OpenAI-compatible model if a key is set, else the offline mock.
"""

from learning_hub.ai.chunking import chunk_text
from learning_hub.ai.llm import get_llm
from learning_hub.ai.rag import RagConfig, RagPipeline, load_documents

documents = load_documents()
print(f"Loaded {len(documents)} documents: {', '.join(d.id for d in documents)}\n")

# 1. Chunking: the same text split three ways.
text = documents[0].text
for strategy in ("fixed", "recursive", "sentence"):
    chunks = chunk_text(text, strategy, size=300, overlap=30)
    print(f"{strategy:9} -> {len(chunks)} chunks; first ends with ...{chunks[0][-40:]!r}")

# 2. Retrieval: compare dense, keyword and hybrid search for one question.
pipeline = RagPipeline(documents)
question = "Which HTTP status code is returned when the rate limit bucket is empty?"
print(f"\nQuestion: {question}")
for mode in ("dense", "bm25", "hybrid"):
    hits = pipeline.retrieve(question, RagConfig(mode=mode, top_k=3))
    print(f"  {mode:6} -> " + ", ".join(f"{h.chunk.id} ({h.score:.3f})" for h in hits))

# 3. Generation: answer with citations.
llm = get_llm()
result = pipeline.answer(question, RagConfig(mode="hybrid", reranker="overlap", top_k=3), llm)
print(f"\nModel: {result['model']}")
print(f"Answer: {result['answer']}")
for citation in result["citations"]:
    print(f"  [{citation['number']}] {citation['title']} ({citation['doc_id']})")

# 4. Grounding: a question the documents cannot answer.
missing = pipeline.answer("What is the CEO's favourite colour?", RagConfig(), llm)
print(f"\nUnanswerable question -> {missing['answer']}")
