# Getting started

## Install and run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m learning_hub
```

Open <http://127.0.0.1:8000>. Options:

```bash
python -m learning_hub --port 9000
python -m learning_hub --host 0.0.0.0     # only on a network you trust
```

### Docker

```bash
docker build -t interview-learning-hub .
docker run --rm -p 8000:8000 -v hub-data:/data \
  -e NVIDIA_API_KEY="$NVIDIA_API_KEY" interview-learning-hub
```

The `hub-data` volume keeps your progress between runs.

## A first session

1. **Dashboard** shows solved problems, reviews due and study progress.
2. **DSA**: open *Two Sum*, write a solution, press **Run tests** (or Ctrl+Enter). Once it passes, the problem is scheduled for review tomorrow.
3. **System design**: read *Caching*, take the quiz, then open *URL shortener* and start a mock interview.
4. **AI engineering**: read the RAG lesson, then in the RAG lab ask a question and press **Compare retrievers**.

## Configuration

All settings are environment variables; see `.env.example`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `LEARNING_HUB_DATA` | `var` | Directory for the SQLite database `hub.db` |
| `LEARNING_HUB_RUN_TIMEOUT` | `5` | Seconds allowed per code submission |
| `LEARNING_HUB_RUN_MEMORY_MB` | `512` | Memory limit per submission |
| `HOST`, `PORT` | `127.0.0.1`, `8000` | Where the server listens |
| `LLM_PROVIDER` | `auto` | `auto`, `nvidia`, `openai` or `mock` |
| `NVIDIA_API_KEY`, `OPENAI_API_KEY` | unset | Enable a real model |

The app does not read `.env` files itself. Export the variables, or run `set -a; source .env; set +a` first.

## Reset your progress

Stop the app and delete `var/hub.db` (or the Docker volume).

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Every submission reports a crash | The memory limit is too low for your Python build; raise `LEARNING_HUB_RUN_MEMORY_MB`. |
| "Model call failed" in an AI lab | The provider rejected or timed out the request. Check the key and model name, or switch the lab to the mock model. |
| A provider is greyed out | Its API key is not set in the environment the server was started from. |
| Port already in use | Start with `--port` and another number. |
