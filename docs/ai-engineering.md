# AI engineering guide

The AI track is built from scratch with no framework, so every step is readable. All code is in `learning_hub/ai/`.

| File | What it teaches |
| --- | --- |
| `llm.py` | One `chat()` interface over NVIDIA, OpenAI-compatible endpoints and an offline mock |
| `chunking.py` | Fixed, recursive and sentence chunking |
| `embeddings.py` | A local hashing TF-IDF embedder and a remote embeddings client |
| `retrieval.py` | BM25, a vector store, reciprocal rank fusion, rerankers |
| `rag.py` | The pipeline: load, chunk, index, retrieve, rerank, answer with citations |
| `tools.py` | Agent tools: document search, a safe calculator, a sandboxed Python runner |
| `agent.py` | A ReAct loop and a plan-and-execute wrapper |
| `evals.py` | Retrieval metrics, answer metrics, LLM judges, experiments |
| `lessons.py` | The lesson text and interview questions shown in the app |

The sample corpus (`learning_hub/data/corpus/`) is eight short documents about a fictional cloud product. The golden set (`learning_hub/data/golden.json`) has 20 questions with reference answers and the evidence text.

## RAG

```python
from learning_hub.ai.llm import get_llm
from learning_hub.ai.rag import RagConfig, RagPipeline

pipeline = RagPipeline()  # loads the sample corpus
config = RagConfig(chunker="recursive", chunk_size=500, chunk_overlap=50, mode="hybrid", reranker="overlap", top_k=4)
result = pipeline.answer("How long is the audit log kept?", config, get_llm())
print(result["answer"])  # ... kept for 400 days ... [1]
print(result["citations"])
```

| Setting | Values | Effect |
| --- | --- | --- |
| `chunker` | `fixed`, `recursive`, `sentence` | Where text is cut |
| `chunk_size`, `chunk_overlap` | characters | Precision against context; overlap protects boundary facts |
| `embedder` | `local`, `nvidia`, `openai` | How chunks become vectors |
| `mode` | `dense`, `bm25`, `hybrid` | Meaning, exact terms, or both fused by reciprocal rank |
| `reranker` | `none`, `overlap`, `llm` | Reorder the candidates before keeping `top_k` |
| `top_k`, `candidates` | integers | How many chunks reach the prompt, and how many are reranked |

In the **RAG lab**:

- **Ask** shows the answer, the retrieved chunks, which retriever found each (`dense #1`, `bm25 #3`) and which were cited.
- **Compare retrievers** runs the same question through dense, BM25 and hybrid side by side.
- **Preview chunks** shows how the current chunking settings cut the documents.
- **Documents** lets you upload TXT, Markdown or PDF files (kept in memory until restart).

Things to try:

1. Set chunker `fixed`, size 150, overlap 0. Ask about Enterprise uptime. The fact is often cut in half.
2. Ask "What does HTTP 429 mean?" with `dense`, then `bm25`. Exact tokens favour BM25.
3. Ask something the documents do not cover and check that the answer is a refusal.

## Agents

```python
from learning_hub.ai.agent import Agent
from learning_hub.ai.llm import get_llm
from learning_hub.ai.rag import RagPipeline
from learning_hub.ai.tools import build_tools

agent = Agent(get_llm(), build_tools(RagPipeline()), max_steps=6)
result = agent.run("How much is the Team plan per month, and what is 49 * 12?")
for step in result.steps:
    print(step.number, step.thought, step.action, step.action_input, step.observation)
print(result.answer, result.stopped)
```

The loop in `Agent.run`:

1. Build a prompt from the tool descriptions, the question and the scratchpad of earlier steps.
2. Parse the reply into `Thought`, `Action`, `Action Input` or `Final Answer`.
3. Run the tool and append the `Observation`. Unknown tools, tool exceptions and malformed replies become observations so the model can recover.
4. Stop on a final answer or when `max_steps` is reached (`stopped == "max_steps"`).

`PlanAndExecute` asks the model for a short list of sub-questions, runs the agent on each, then combines the results.

Safety choices worth explaining in an interview:

- The calculator parses the expression into a syntax tree and evaluates only numbers, arithmetic operators and a whitelist of math functions. It never calls `eval`.
- The `python` tool uses the same resource-limited subprocess as the DSA judge.
- A stop sequence prevents the model from writing its own observations.

### Build one yourself

`examples/06_build_an_agent.py` builds an agent in four steps: the bare loop with one tool, your own
tools, failure handling, and the `Agent` class. The points it makes:

- **The description is the tool's interface.** It is all the model knows, so state what the tool does,
  what the input looks like and what comes back.
- **Validate tool input.** The model writes it, so treat it like user input.
- **Return errors as text.** `Agent.run` turns exceptions, unknown tool names and badly formatted replies
  into observations, so the model can recover instead of the program crashing.
- **Always cap the steps.** `max_steps` is what stops a confused agent from looping and spending money.

### Giving an agent context

A model knows only what is in its prompt, so most of the work of making an agent useful is deciding what
goes in. `examples/07_agent_context.py` shows each kind, using `learning_hub/ai/context.py`.

| Kind of context | How to provide it | Use it for |
| --- | --- | --- |
| Instructions | System prompt, or an `Instructions` section | Role, rules, output format |
| Facts about the user or task | `Agent(..., context=...)` | Small, always-relevant data |
| Knowledge base | A search tool (`search_docs`) | Anything too big to inline |
| Conversation | `ConversationMemory.render()` | Follow-up questions |
| Long-term memory | `NoteStore` loaded at session start | Preferences, earlier decisions |
| Tool results | Observations appended by the loop | What the agent just found out |

```python
from learning_hub.ai.agent import Agent
from learning_hub.ai.context import ContextBuilder, ConversationMemory
from learning_hub.ai.llm import get_llm
from learning_hub.ai.rag import RagPipeline
from learning_hub.ai.tools import build_tools

memory = ConversationMemory(keep_last=4)
memory.add("user", "My deployment region is Frankfurt.")

context = (
    ContextBuilder(budget=800)  # tokens, estimated at four characters each
    .add("Instructions", "Answer in one sentence.", priority=3)
    .add("Customer", "The customer is on the Team plan and it renews on 1 April.", priority=2)
    .add("Conversation", memory.render(), priority=1)
    .build()
)
agent = Agent(get_llm(), build_tools(RagPipeline()), context=context)
print(agent.run("Which plan is the customer on?").answer)  # answered from context, no tool call
```

`context` can be set on the agent or passed per call with `agent.run(question, context=...)`. It is placed
in the user message as a `Context:` section ahead of the question.

Guidelines:

- **Inline what is small and always needed; put the rest behind a tool.** Retrieval on demand keeps the
  prompt short and the agent decides when it needs more.
- **Set a budget and priorities.** `ContextBuilder` packs sections from the highest priority down, trims
  the first that does not fit and drops the rest; `report()` shows what was cut. More context is not
  better: irrelevant text costs tokens and distracts the model.
- **Compact history.** `ConversationMemory` keeps recent turns verbatim and shortens older ones. The
  default keeps each turn's first sentence; pass `compact=` to summarise with a model instead.
- **Separate trusted from untrusted text.** Instructions you wrote are trusted. Retrieved pages, uploads
  and tool output are not and may contain prompt injection. Wrap them with `untrusted(text, source)` and
  do not give an agent that reads them tools that can cause harm without confirmation. Fencing lowers the
  risk; it does not remove it.
- **Keep the layout stable.** Fixed instructions first, changing content last, so provider prompt caches
  can reuse the prefix.

The offline mock model answers from context by picking the line that best matches the question. It shows
the mechanics; it does not follow instructions such as "answer in one sentence" and it is not a test of
resistance to prompt injection. Use a real provider for that.

## Evals

```python
from learning_hub.ai import evals
from learning_hub.ai.llm import get_llm
from learning_hub.ai.rag import RagConfig, RagPipeline

results = evals.run_experiment(
    RagPipeline(),
    [RagConfig(mode="hybrid"), RagConfig(mode="bm25"), RagConfig(chunk_size=150, chunk_overlap=0)],
    llm=get_llm(),
    with_judges=True,
)
for r in results:
    print(r["name"], r["metrics"])
```

| Metric | Question it answers |
| --- | --- |
| Hit rate | Was any evidence chunk in the top k? |
| Recall@k | What share of the evidence chunks were retrieved? |
| Precision@k | What share of retrieved chunks were evidence? |
| MRR | How high was the first evidence chunk? |
| nDCG | Are evidence chunks near the top, relative to the ideal order? |
| Contains answer | Does the answer include the reference text? |
| Exact match | Does the answer equal the reference after normalisation? |
| Token F1 | How many words does the answer share with the reference? |
| Faithfulness (1–5) | LLM judge: is the answer supported by the retrieved context? |
| Relevance (1–5) | LLM judge: does the answer address the question? |

A chunk counts as evidence when it comes from the golden document and contains the golden evidence text. Because chunking changes which chunks qualify, relevance is computed per index rather than stored as fixed chunk ids.

The **Evals lab** runs up to six configurations, shows the metrics side by side with the best value in bold, lists per-question results and saves each run to SQLite.

Exact match is usually near zero for generated sentences; that is expected and is why lenient metrics and judges exist.

## The mock model

`MockLLM` makes the whole track work offline and makes tests deterministic. It is not intelligent:

- RAG answers are the context sentences that share the most terms with the question.
- The agent searches first, uses the calculator when it sees arithmetic and uses Python when asked for code.
- Judges score by word overlap.

Use it to learn the mechanics, then switch to a real model to see realistic behaviour.

## Extend it

- **New tool**: append `Tool(name, description, function)` to the list passed to `Agent`.
- **New retriever**: add a scorer next to `BM25` in `retrieval.py` and a branch in `Retriever.search`.
- **Your own corpus**: `RagPipeline(load_documents("path/to/folder"))`, and write a golden file in the same shape as `golden.json`.
