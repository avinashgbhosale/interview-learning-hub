# Study roadmap

An 8-week plan at about 90 minutes a day. Adjust the pace, keep the order.

## Daily routine

| Minutes | Activity |
| --- | --- |
| 15 | Clear the DSA review queue: re-solve each due problem from memory, then grade yourself |
| 45 | One or two new DSA problems. Spend 20 minutes before opening a hint |
| 30 | System design or AI engineering, alternating days |

## Weeks 1–2: foundations

- **DSA**: Arrays, Hashing, Two Pointers, Sliding Window, Stack (16 problems).
- **System design**: Scalability, Load balancing, Caching, CDN, Databases, Indexing. Take each quiz.
- **AI**: *LLM foundations* and *RAG* lessons. Run `examples/02_rag_pipeline.py` and read `learning_hub/ai/chunking.py`.

## Weeks 3–4: core patterns

- **DSA**: Binary Search, Linked List, Trees (10 problems).
- **System design**: Replication, Sharding, Consistent hashing, CAP, Message queues. Read the URL shortener, rate limiter and distributed cache cases.
- **AI**: RAG lab. For one question, change one setting at a time (chunk size, retriever, reranker) and note what moves. Upload a document of your own.

## Weeks 5–6: harder material

- **DSA**: Graphs, Heaps, Backtracking (11 problems).
- **System design**: Rate limiting, API design, Reliability, Observability, Unique IDs. Read the chat, news feed and notification cases. Two timed mock interviews a week.
- **AI**: *Agents* lesson and Agent lab. Read `learning_hub/ai/agent.py` end to end; it is about 200 lines. Add a tool of your own as in `examples/03_agent.py`.

## Weeks 7–8: interview conditions

- **DSA**: Dynamic Programming (6 problems), then only the review queue plus timed re-solves of Medium problems (25 minutes each, talking out loud).
- **System design**: the remaining cases (video streaming, ride sharing, autocomplete, crawler). A mock interview every other day; compare with the worked design afterwards and re-read the concepts you missed.
- **AI**: *Evaluation* lesson and Evals lab. Run `examples/04_evals.py`, find the worst configuration, and explain from the per-question rows why it fails.

## What "done" looks like

- You can solve a Medium problem in 25 minutes and state its time and space complexity.
- You can drive a 40-minute design discussion through all seven phases without prompting, with numbers.
- You can whiteboard a RAG pipeline and an agent loop, name three ways each fails, and say how you would measure a fix.

## Portfolio ideas built on this repo

- Add a new retriever or reranker and show its effect in the Evals lab.
- Replace the sample corpus with documents from a domain you know and write a golden set for it.
- Add an agent tool that calls a real API, with an approval step.
