# Interview Learning Hub

One app to prepare for software interviews and learn to build with LLMs:

| Track | What you do |
| --- | --- |
| **DSA practice** | Solve 43 classic problems in the browser. Your code runs against hidden tests in a sandbox, and solved problems return on a spaced-repetition schedule. An AI coach reviews your code and gives hints without the answer. |
| **System design** | Study 16 concepts with quizzes and 10 worked case studies, size systems with an estimator, and run mock interviews: self-scored against a checklist, or with an AI interviewer that asks follow-ups and grades each phase. |
| **AI engineering** | Four lessons and three labs where you change settings and see the effect: a RAG pipeline, a ReAct agent built from scratch, and an evaluation harness. |

Everything runs offline. The AI labs use a deterministic mock model until you add an API key.

## Quick start

```bash
git clone https://github.com/avinashgbhosale/interview-learning-hub.git
cd interview-learning-hub
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m learning_hub            # open http://127.0.0.1:8000
```

Or with Docker:

```bash
docker build -t interview-learning-hub .
docker run --rm -p 8000:8000 -v hub-data:/data interview-learning-hub
```

Requires Python 3.10 or newer. Code submissions use POSIX resource limits, so on Windows run the app under WSL or Docker.

## Use a real model (optional)

```bash
export NVIDIA_API_KEY=nvapi-...        # NVIDIA API Catalog, https://build.nvidia.com
# or any OpenAI-compatible endpoint
export OPENAI_API_KEY=sk-...
export OPENAI_BASE_URL=http://localhost:11434/v1   # e.g. Ollama
export OPENAI_MODEL=llama3.1
```

Restart the app and pick the provider in each lab. See [docs/llm-providers.md](docs/llm-providers.md).

## Examples

Each script is self-contained and prints what it is doing:

```bash
python examples/01_dsa_runner.py      # judge solutions against hidden tests
python examples/02_rag_pipeline.py    # chunk, retrieve, answer with citations
python examples/03_agent.py           # ReAct trace, step limit, plan-and-execute
python examples/04_evals.py           # compare RAG configurations on a golden set
python examples/05_system_design.py
python examples/06_build_an_agent.py     # an agent from a bare loop up: tools, failures, step limit
python examples/07_agent_context.py      # giving an agent context: facts, retrieval, memory, budgets   # estimator and a case study
```

## Documentation

- [Getting started](docs/getting-started.md): install, run, configure
- [Study roadmap](docs/study-roadmap.md): an 8-week plan using all three tracks
- [DSA guide](docs/dsa.md): the problem bank, the judge, spaced repetition, adding problems
- [System design guide](docs/system-design.md): the framework, concepts, cases, adding content
- [AI engineering guide](docs/ai-engineering.md): RAG, agents and evals, with the code behind each
- [LLM providers](docs/llm-providers.md): NVIDIA, OpenAI-compatible endpoints, the mock model
- [Architecture](docs/architecture.md): layout, data flow, API reference, security notes

## Development

```bash
ruff check . && ruff format --check .
pytest

# browser tests (optional)
pip install -e ".[e2e]" && playwright install chromium
pytest tests/e2e
```

The test suite runs every reference solution through the judge and exercises the AI stack with the mock model, so it needs no network or API key. The browser tests drive the real UI in headless Chromium against a throwaway database; plain `pytest` skips them when Playwright is not installed, and CI runs them in a separate job.

## Security note

The DSA judge and the agent's `python` tool execute the code you type. They run in a separate process with CPU, memory, file-size and time limits, but this is not a hardened sandbox. The server listens on `127.0.0.1` by default; do not expose it to an untrusted network.

## License

MIT
