# Architecture

## Layout

```
learning_hub/
  __main__.py        python -m learning_hub
  app.py             FastAPI routes; create_app() wires everything together
  db.py              SQLite schema and a small thread-safe wrapper
  dsa/               problems.py (bank), runner.py (judge), progress.py (spaced repetition)
  sysdesign/         concepts.py, cases.py, estimator.py
  ai/                llm, chunking, embeddings, retrieval, rag, tools, agent, evals, lessons
  data/              corpus/*.md and golden.json for the AI labs
  static/            index.html, app.js, app.css (single-page UI, no build step)
examples/            runnable scripts, one per topic
tests/               pytest suite, offline
docs/                these guides
```

## Design choices

| Choice | Reason |
| --- | --- |
| Content as Python data | Problems, concepts and cases are reviewed and tested like code; no content database to migrate |
| SQLite for state | Only progress, quiz results and experiments are mutable; one file, no server |
| No LLM framework | The point is to see retrieval, the agent loop and metrics in plain code |
| Offline mock model | The app, examples and tests work without a key or network |
| Vanilla JS front end | No Node toolchain; the UI is three static files |
| Subprocess judge | User code never runs inside the server process |

## Request flow

```
browser (static/app.js)
   |  fetch /api/...
   v
FastAPI (app.py) --+--> dsa.runner --> child python process (limits, timeout)
                   +--> dsa.progress / db.py --> var/hub.db
                   +--> sysdesign.* (pure functions over static content)
                   +--> ai.rag.RagPipeline --> chunking -> embeddings -> retrieval -> llm
                   +--> ai.agent.Agent --> llm <-> tools (search_docs, calculator, python)
                   +--> ai.evals --> RagPipeline + llm, results saved to db
```

`RagPipeline` caches one index per combination of chunker, chunk size, overlap and embedder. Retrieval mode, reranker and top-k only affect a query, so changing them is instant. Adding or removing a document clears the cache.

## Data model

| Table | Holds |
| --- | --- |
| `attempts` | Every DSA submission: problem, pass/fail, code, time |
| `reviews` | Spaced-repetition state per problem: repetitions, interval, ease, due date |
| `solution_views` | Problems whose solution was revealed |
| `study_progress` | Concepts, cases and lessons marked as studied |
| `quiz_results` | Concept quiz scores and mock-interview scores |
| `experiments` | Saved evaluation runs: configuration, metrics, per-question rows |

## API reference

Interactive docs are at `/docs` while the app runs.

| Method and path | Purpose |
| --- | --- |
| `GET /api/health` | Liveness |
| `GET /api/overview` | Dashboard numbers |
| `POST /api/study/{concept\|case\|lesson}/{id}?done=` | Mark as studied |
| `GET /api/dsa/problems`, `GET /api/dsa/problems/{id}` | List and read problems |
| `POST /api/dsa/problems/{id}/submit` | Judge code `{code}` |
| `POST /api/dsa/problems/{id}/review`, `POST .../hint` | AI code review and hint `{code, given?, provider?, model?}`; runs the tests, records nothing |
| `GET /api/dsa/problems/{id}/solution` | Reveal the reference solution |
| `GET /api/dsa/review`, `POST /api/dsa/review/{id}` | Review queue; grade `{grade}` |
| `GET /api/sysdesign/concepts[/{id}]`, `POST .../quiz` | Concepts and quiz grading |
| `GET /api/sysdesign/cases[/{id}]`, `GET\|POST .../mock` | Cases and mock interviews |
| `POST /api/sysdesign/cases/{id}/interview` | Next AI interviewer question for `{history: [{role, text}], provider?, model?}` |
| `POST /api/sysdesign/cases/{id}/interview/feedback` | Grade the transcript and save the result |
| `POST /api/sysdesign/estimate` | Estimator |
| `GET /api/ai/config` | Providers, embedders and default settings |
| `GET /api/ai/lessons[/{id}]` | Lessons |
| `GET\|POST /api/ai/documents`, `PUT\|DELETE /api/ai/documents/{name}` | Corpus management |
| `POST /api/ai/rag/query`, `/compare`, `/chunks` | RAG lab |
| `POST /api/ai/agent` | Agent lab |
| `GET /api/ai/evals/golden`, `POST /api/ai/evals/run` | Golden set; run an evaluation |
| `GET\|DELETE /api/ai/evals/experiments`, `GET .../{id}` | Saved runs |

## Security

- **Code execution**: the judge and the agent's `python` tool run what the user types, in a child process with `python -I`, a scratch directory, a minimal environment, CPU/memory/file-size limits and a wall-clock kill. This limits accidents; it is not a container or seccomp sandbox, and the process can still read files the server user can read and open network connections.
- **Network exposure**: the server binds to `127.0.0.1` by default and has no authentication. The Docker image binds to `0.0.0.0` inside the container; publish the port only to hosts you trust.
- **Calculator**: evaluates a whitelisted syntax tree, never `eval`.
- **Uploads**: limited to 5 MB and to `.txt`, `.md`, `.pdf`; names are sanitised and content is kept in memory only.
- **Secrets**: API keys come from environment variables and are not logged, stored or returned.
- **Front end**: all content is inserted as text nodes, never as HTML.

## Testing

`pytest` covers every reference solution through the real judge, judge failure modes, scheduling, content integrity, each AI component with the mock model, and the HTTP API through FastAPI's test client. `tests/e2e` drives the UI in headless Chromium (Playwright) against a real server with an empty database: every page must render without JavaScript errors, and the main flows must work. CI runs it as its own job, and also runs the examples and builds the Docker image.
