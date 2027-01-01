# LLM providers

The AI track talks to models through one small interface (`learning_hub/ai/llm.py`):

```python
from learning_hub.ai.llm import get_llm

llm = get_llm()  # picks a provider from the environment
print(llm.provider, llm.model)
print(llm.chat([{"role": "user", "content": "Say hello."}], max_tokens=50))
```

## Provider selection

`LLM_PROVIDER` chooses the default. With `auto` (the default) the first configured provider wins: `nvidia`, then `openai`, then `mock`. Each lab also has a model picker.

## NVIDIA API Catalog

Create a key at <https://build.nvidia.com>.

```bash
export NVIDIA_API_KEY=nvapi-...
```

| Variable | Default |
| --- | --- |
| `NVIDIA_BASE_URL` | `https://integrate.api.nvidia.com/v1` |
| `NVIDIA_MODEL` | `nvidia/nemotron-3-ultra-550b-a55b` |
| `NVIDIA_EMBED_MODEL` | `nvidia/nemotron-3.5-embed-8b` |

The catalog changes often and individual models are sometimes unavailable. List what your key can use and override the defaults if a call fails:

```bash
curl -s https://integrate.api.nvidia.com/v1/models -H "Authorization: Bearer $NVIDIA_API_KEY"
export NVIDIA_MODEL=<a chat model id from the list>
```

If the embedding model is unavailable, keep `Embeddings` on the local option in the labs; chat still uses NVIDIA.

## OpenAI-compatible endpoints

Anything that serves `/chat/completions` works: OpenAI, Ollama, vLLM, LM Studio, and most gateways.

```bash
# OpenAI
export OPENAI_API_KEY=sk-...

# Ollama on your machine
export OPENAI_API_KEY=ollama
export OPENAI_BASE_URL=http://localhost:11434/v1
export OPENAI_MODEL=llama3.1
export OPENAI_EMBED_MODEL=nomic-embed-text
```

| Variable | Default |
| --- | --- |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` |
| `OPENAI_MODEL` | `gpt-4o-mini` |
| `OPENAI_EMBED_MODEL` | `text-embedding-3-small` |

## The mock model

Always available, needs no key and gives the same output every time. It copies sentences from retrieved text instead of reasoning; see the [AI engineering guide](ai-engineering.md#the-mock-model). Force it with `LLM_PROVIDER=mock`. For the AI interviewer and code coach it follows a script and grades by simple rules, so use a real model when you want real feedback.

## Embeddings

| Option | What it is |
| --- | --- |
| `local` | Hashed words and word pairs with TF-IDF weights, 512 dimensions. Offline and deterministic; matches vocabulary, not meaning. |
| `nvidia` | `NVIDIA_EMBED_MODEL` through the catalog, with separate `query` and `passage` input types. |
| `openai` | `OPENAI_EMBED_MODEL` at `OPENAI_BASE_URL`. |

## Errors and cost

- Calls retry on timeouts, HTTP 429 and 5xx responses, then raise `LLMError`. The API returns this as HTTP 502 with the provider's message.
- An evaluation run with answers and judges makes about three model calls per question per configuration. Use the **Questions** field to run a subset first.
- Keys are read from the environment only and are never written to disk or returned by the API.
