"""Short, interview-oriented lessons for the AI engineering section."""

from __future__ import annotations

from typing import Any

LESSONS: list[dict[str, Any]] = [
    {
        "id": "foundations",
        "title": "LLM foundations",
        "summary": "What a model call actually is, and the knobs you control.",
        "sections": [
            {
                "heading": "A model call",
                "body": (
                    "A chat model maps a list of messages to the next chunk of text, one token at a "
                    "time. It has no memory between calls: everything it should know must be in the "
                    "prompt. The context window limits prompt plus reply, and cost and latency grow "
                    "with both."
                ),
            },
            {
                "heading": "Controls",
                "bullets": [
                    "System prompt: role, rules and output format. Put stable instructions here.",
                    "Temperature: 0 for extraction, grading and tool use; higher for brainstorming.",
                    "Max tokens and stop sequences bound the reply.",
                    "Few-shot examples steer format better than adjectives do.",
                    "Structured output: ask for JSON, then validate and retry; never trust the shape blindly.",
                ],
            },
            {
                "heading": "When a prompt is not enough",
                "bullets": [
                    "The model lacks facts: retrieve them (RAG).",
                    "The model must act or compute: give it tools (agents).",
                    "The model needs a style or a narrow skill at low cost: fine-tune.",
                    "Try them in that order; each step costs more than the last.",
                ],
            },
            {
                "heading": "In this app",
                "body": (
                    "learning_hub/ai/llm.py wraps NVIDIA API Catalog and any OpenAI-compatible "
                    "endpoint behind one chat() method, and ships an offline mock model so every "
                    "lab runs without a key."
                ),
            },
        ],
        "questions": [
            {
                "q": "Why does a chatbot 'forget' earlier turns?",
                "a": "The model is stateless. The application resends history each call and must trim or summarise it when it outgrows the context window.",
            },
            {
                "q": "When would you fine-tune instead of using RAG?",
                "a": "When the gap is behaviour (format, tone, a narrow task) rather than knowledge. Facts that change belong in retrieval, because updating an index is cheaper than retraining.",
            },
            {
                "q": "What is a hallucination and how do you reduce it?",
                "a": "A fluent claim unsupported by the input or by fact. Ground the model with retrieved context, ask for citations, allow 'I don't know', lower the temperature and measure faithfulness.",
            },
        ],
    },
    {
        "id": "rag",
        "title": "Retrieval-augmented generation",
        "summary": "Give the model the right passages at question time instead of hoping it memorised them.",
        "sections": [
            {
                "heading": "The pipeline",
                "bullets": [
                    "Ingest: load documents and split them into chunks.",
                    "Index: embed each chunk and store the vectors; also build a keyword index.",
                    "Retrieve: embed the question and find the nearest chunks.",
                    "Rerank: reorder the candidates with a more precise scorer.",
                    "Generate: put the top chunks in the prompt and ask for an answer with citations.",
                ],
            },
            {
                "heading": "Chunking",
                "body": (
                    "Chunk size is the main trade-off. Small chunks match precisely but lose "
                    "surrounding context; large chunks keep context but dilute the embedding and "
                    "waste prompt space. Fixed-size splitting can cut a sentence in half; recursive "
                    "splitting prefers paragraph, then line, then sentence boundaries. Overlap "
                    "protects facts that sit on a boundary."
                ),
            },
            {
                "heading": "Retrieval",
                "bullets": [
                    "Dense (embeddings) matches meaning and handles paraphrase.",
                    "Sparse (BM25) matches exact terms: ids, error codes, names, numbers.",
                    "Hybrid runs both and merges the ranked lists, usually with reciprocal rank fusion, which needs no score calibration.",
                    "Retrieve many candidates (20 to 50), rerank, keep few (3 to 5).",
                ],
            },
            {
                "heading": "Common failures",
                "bullets": [
                    "The answer is not in the index: an ingestion problem.",
                    "It is in the index but was not retrieved: chunking, embeddings or query wording.",
                    "It was retrieved but the model ignored it: too much context or a weak prompt.",
                    "Measure retrieval and generation separately, or you will tune the wrong half.",
                ],
            },
            {
                "heading": "In this app",
                "body": (
                    "The RAG lab lets you change chunker, size, overlap, retrieval mode, reranker "
                    "and top-k and see the retrieved chunks, which retriever found each one, and "
                    "the cited answer. Code: chunking.py, embeddings.py, retrieval.py, rag.py."
                ),
            },
        ],
        "questions": [
            {
                "q": "Why combine BM25 with vector search?",
                "a": "They fail differently. Embeddings blur rare exact tokens such as product codes; BM25 misses paraphrases. Fusing the two ranked lists recovers both kinds of match.",
            },
            {
                "q": "How do you choose chunk size?",
                "a": "Empirically: build a small golden set, sweep sizes and overlaps and compare recall@k and answer quality. Start near 300 to 800 characters with 10 to 20 percent overlap.",
            },
            {
                "q": "What does a reranker add?",
                "a": "First-stage retrieval scores query and passage independently, which is fast but coarse. A reranker reads them together, so it is more accurate but too slow for the whole corpus; use it on the top candidates.",
            },
            {
                "q": "How do you keep answers grounded?",
                "a": "Instruct the model to use only the context, require citations, allow refusal, and check faithfulness with an automatic judge on a sample.",
            },
        ],
    },
    {
        "id": "agents",
        "title": "Agents and tool use",
        "summary": "A loop in which the model decides the next action, observes the result and continues.",
        "sections": [
            {
                "heading": "The loop",
                "body": (
                    "An agent is a while loop around a model call. Each turn the model sees the "
                    "goal, the tool descriptions and the history, and returns either a tool call or "
                    "a final answer. The program runs the tool and appends the observation. ReAct "
                    "adds a written thought before each action, which improves tool choice and "
                    "makes the trace readable."
                ),
            },
            {
                "heading": "Tools",
                "bullets": [
                    "A tool is a name, a description and a function. The description is a prompt: be specific about input format.",
                    "Keep tools few and distinct; overlapping tools confuse the model.",
                    "Return errors as observations so the model can correct itself.",
                    "Validate arguments and sandbox anything that executes code.",
                ],
            },
            {
                "heading": "Guardrails",
                "bullets": [
                    "A step limit, a time limit and a budget: agents loop.",
                    "Stop sequences so the model cannot invent its own observations.",
                    "Human approval for irreversible actions.",
                    "Tool output is untrusted input: it can contain instructions (prompt injection).",
                ],
            },
            {
                "heading": "Patterns",
                "bullets": [
                    "ReAct: decide one step at a time; flexible, can wander.",
                    "Plan-and-execute: plan up front, run each step, then combine; more predictable.",
                    "Router: classify the request and hand it to one specialised prompt.",
                    "Prefer a fixed workflow when the steps are known; use an agent when they are not.",
                ],
            },
            {
                "heading": "In this app",
                "body": (
                    "agent.py implements the ReAct loop and a plan-and-execute wrapper in about 200 "
                    "lines with no framework. Tools (tools.py): document search, a calculator that "
                    "walks the syntax tree instead of calling eval, and a sandboxed Python runner."
                ),
            },
        ],
        "questions": [
            {
                "q": "When should you not use an agent?",
                "a": "When the steps are known in advance. A fixed pipeline is cheaper, faster and testable. Agents earn their cost only when the path depends on intermediate results.",
            },
            {
                "q": "How do you stop an agent from looping forever?",
                "a": "Cap steps, time and spend; detect repeated identical actions; return a clear failure when a cap is hit rather than a guess.",
            },
            {
                "q": "How do you evaluate an agent?",
                "a": "Final-answer correctness on a task set, plus trajectory checks: did it call the right tools with valid arguments, how many steps, what cost, and how often it hit the limit.",
            },
            {
                "q": "What is prompt injection in an agent?",
                "a": "Instructions hidden in retrieved text or tool output that the model follows as if they came from the user. Limit tool permissions, separate data from instructions and require approval for risky actions.",
            },
        ],
    },
    {
        "id": "evals",
        "title": "Evaluation",
        "summary": "Numbers that tell you whether a change made the system better.",
        "sections": [
            {
                "heading": "Why",
                "body": (
                    "LLM systems change behaviour with every prompt edit, model upgrade or chunking "
                    "tweak. Without a fixed set of questions and metrics, each change is a guess. "
                    "Build the golden set first; even twenty examples beat none."
                ),
            },
            {
                "heading": "Retrieval metrics",
                "bullets": [
                    "Hit rate / recall@k: was the evidence in the top k at all?",
                    "Precision@k: how much of what was retrieved is relevant (prompt noise).",
                    "MRR: how high the first relevant result ranks, 1 / rank averaged.",
                    "nDCG: rewards relevant results near the top, normalised by the ideal order.",
                ],
            },
            {
                "heading": "Answer metrics",
                "bullets": [
                    "Exact match: strict; good for short factual answers.",
                    "Token F1: partial credit for overlapping words.",
                    "LLM as judge: faithfulness (is it supported by the context) and relevance (does it answer the question).",
                    "Judges are models too: use a rubric, temperature 0, and spot-check them against human labels.",
                ],
            },
            {
                "heading": "Running experiments",
                "bullets": [
                    "Change one variable at a time and keep the golden set fixed.",
                    "Look at the failing rows, not just the average.",
                    "Track cost and latency beside quality.",
                    "Run the suite in CI so regressions are caught before release.",
                ],
            },
            {
                "heading": "In this app",
                "body": (
                    "The Evals lab runs the golden questions through several configurations and "
                    "shows the metrics side by side with per-question rows. Code: evals.py."
                ),
            },
        ],
        "questions": [
            {
                "q": "Recall@5 is high but answers are wrong. Where is the problem?",
                "a": "Generation, not retrieval. Check whether the evidence is ranked low or buried in noise, then the prompt and the model.",
            },
            {
                "q": "What are the risks of LLM-as-judge?",
                "a": "Bias toward fluent or long answers, inconsistency between runs, and shared blind spots with the model being graded. Calibrate against human labels and use a different, stronger model where possible.",
            },
            {
                "q": "How do you build a golden dataset?",
                "a": "Sample real questions, write reference answers and mark the supporting passage. Include hard and unanswerable cases, and add every production failure you find.",
            },
        ],
    },
]

_BY_ID = {lesson["id"]: lesson for lesson in LESSONS}


def get_lesson(lesson_id: str) -> dict[str, Any] | None:
    return _BY_ID.get(lesson_id)


def lesson_summaries() -> list[dict[str, Any]]:
    return [{"id": lesson["id"], "title": lesson["title"], "summary": lesson["summary"]} for lesson in LESSONS]
