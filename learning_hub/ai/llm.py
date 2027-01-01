"""Chat model providers behind one small interface.

* ``nvidia``  - NVIDIA API Catalog (OpenAI-compatible), key in ``NVIDIA_API_KEY``
* ``openai``  - any OpenAI-compatible endpoint (``OPENAI_API_KEY``, ``OPENAI_BASE_URL``)
* ``mock``    - deterministic offline model, no network, used by tests and as the
                fallback when no key is configured

``LLM_PROVIDER`` picks one explicitly; the default ``auto`` uses the first that
is configured. ``LLM_MODEL`` overrides the model name.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from .text import sentences, terms

NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
OPENAI_BASE_URL = "https://api.openai.com/v1"
OPENAI_DEFAULT_MODEL = "gpt-4o-mini"

Message = dict[str, str]


class LLMError(RuntimeError):
    """The provider could not return a completion."""


class LLM(Protocol):
    provider: str
    model: str

    def chat(
        self,
        messages: list[Message],
        *,
        temperature: float = 0.0,
        max_tokens: int = 800,
        stop: list[str] | None = None,
    ) -> str: ...


@dataclass
class Usage:
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    seconds: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "calls": self.calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "seconds": round(self.seconds, 2),
        }


@dataclass
class OpenAICompatibleLLM:
    """Chat completions against any server that speaks the OpenAI wire format."""

    base_url: str
    api_key: str
    model: str
    provider: str = "openai"
    timeout: float = 120.0
    retries: int = 2
    usage: Usage = field(default_factory=Usage)

    def chat(
        self,
        messages: list[Message],
        *,
        temperature: float = 0.0,
        max_tokens: int = 800,
        stop: list[str] | None = None,
    ) -> str:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if stop:
            body["stop"] = stop
        started = time.perf_counter()
        last_error = "no attempt made"
        for attempt in range(self.retries + 1):
            try:
                response = httpx.post(
                    f"{self.base_url.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=body,
                    timeout=self.timeout,
                )
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
            else:
                if response.status_code == 200:
                    data = response.json()
                    usage = data.get("usage") or {}
                    self.usage.calls += 1
                    self.usage.prompt_tokens += usage.get("prompt_tokens") or 0
                    self.usage.completion_tokens += usage.get("completion_tokens") or 0
                    self.usage.seconds += time.perf_counter() - started
                    message = data["choices"][0]["message"]
                    return (message.get("content") or "").strip()
                last_error = f"HTTP {response.status_code}: {response.text[:300]}"
                if response.status_code not in (408, 429) and response.status_code < 500:
                    break
            if attempt < self.retries:
                time.sleep(1.5 * (attempt + 1))
        raise LLMError(f"{self.provider} request for {self.model} failed: {last_error}")


# --------------------------------------------------------------------- mock
_EXPRESSION = re.compile(r"\d[\d\s.,]*(?:\s*(?:\*\*|[-+*/%^x×])\s*\(?\s*\d[\d\s.,]*\)?)+")
_CONTEXT_BLOCK = re.compile(r"^\[(\d+)\][^\n]*\n(.*?)(?=^\[\d+\]|\Z)", re.S | re.M)


def _section(text: str, label: str) -> str:
    """Return the text following ``label:`` up to the next blank line + label or the end."""
    match = re.search(rf"^{label}:[ \t]*(.*?)(?=\n\n[A-Z][A-Za-z ]+:|\Z)", text, re.S | re.M)
    return match.group(1).strip() if match else ""


def _overlap(query_terms: set[str], text: str) -> float:
    if not query_terms:
        return 0.0
    return len(query_terms & set(terms(text))) / len(query_terms)


def find_expression(text: str) -> str | None:
    match = _EXPRESSION.search(text)
    if not match:
        return None
    expression = match.group(0).strip().rstrip(".,")
    expression = expression.replace("×", "*").replace("x", "*").replace("^", "**").replace(",", "")
    return expression


@dataclass
class MockLLM:
    """A rule-based stand-in for a chat model.

    It reads the ``[task:...]`` tag at the start of the system prompt and answers
    the way a careful model would: extractive answers with citations for RAG,
    tool calls for the agent, JSON for judges and planners. Output is a pure
    function of the input, so tests and offline demos are reproducible.
    """

    provider: str = "mock"
    model: str = "mock-extractive"
    usage: Usage = field(default_factory=Usage)

    def chat(
        self,
        messages: list[Message],
        *,
        temperature: float = 0.0,
        max_tokens: int = 800,
        stop: list[str] | None = None,
    ) -> str:
        self.usage.calls += 1
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        user = "\n\n".join(m["content"] for m in messages if m["role"] != "system")
        task = re.match(r"\[task:(\w+)\]", system)
        handler = getattr(self, f"_{task.group(1)}", None) if task else None
        if handler is None:
            return "[mock model] " + " ".join(user.split())[:200]
        return handler(user)

    # ------------------------------------------------------------------ rag
    def _rag(self, user: str) -> str:
        question = _section(user, "Question")
        context = _section(user, "Context")
        query = set(terms(question))
        scored = []
        for number, body in _CONTEXT_BLOCK.findall(context):
            for position, sentence in enumerate(sentences(body)):
                if sentence.startswith("#"):  # a heading names a topic, it does not answer anything
                    continue
                score = _overlap(query, sentence)
                if score > 0:
                    scored.append((-score, int(number), position, sentence))
        scored.sort()
        if not scored or -scored[0][0] < 0.34:
            return "I don't know based on the provided documents."
        best = -scored[0][0]
        picked = [s for s in scored if -s[0] >= best * 0.8][:2]
        return " ".join(f"{sentence} [{number}]" for _, number, _, sentence in picked)

    # ---------------------------------------------------------------- agent
    def _agent(self, user: str) -> str:
        question = _section(user, "Question")
        observations = re.findall(r"^Observation: (.*?)(?=^(?:Thought|Action|Observation):|\Z)", user, re.S | re.M)
        actions = re.findall(r"^Action: (\w+)", user, re.M)
        expression = find_expression(question)
        wants_code = bool(re.search(r"\b(python|code|script|program)\b", question, re.I))
        question_text = _EXPRESSION.sub(" ", question) if expression else question
        question_text = re.sub(
            r"[\s,;]*(?:\b(?:and|then|also|what is|what's|compute|calculate)\b[\s,]*)*[?.\s]*$", "", question_text
        )
        wants_docs = len([t for t in terms(question_text) if not t.isdigit()]) >= 3 and not wants_code

        # Context handed to the agent up front: if a line of it answers the question, no search is needed.
        known = ""
        if wants_docs:
            query = set(terms(question_text))
            lines = [
                re.sub(r"^(?:user|assistant)\s*:\s*", "", s.lstrip("- ").strip())
                for line in _section(user, "Context").splitlines()
                for s in sentences(line)
                if not line.startswith("#")
            ]
            known = max(lines, key=lambda s: _overlap(query, s), default="")
            if _overlap(query, known) < 0.5:
                known = ""

        if wants_docs and not known and "search_docs" not in actions:
            return (
                "Thought: I should look this up in the documents first.\n"
                f"Action: search_docs\nAction Input: {question_text.strip()}"
            )
        if expression and "calculator" not in actions:
            return (
                "Thought: This needs exact arithmetic, so I will use the calculator.\n"
                f"Action: calculator\nAction Input: {expression}"
            )
        if wants_code and "python" not in actions:
            code = re.search(r"```(?:python)?\n(.*?)```", question, re.S)
            snippet = code.group(1).strip() if code else "print(sum(range(1, 11)))"
            return f"Thought: I will run code for this.\nAction: python\nAction Input: {snippet}"
        if not observations and not known:
            return (
                "Thought: I can answer directly.\nFinal Answer: I could not find a tool that helps with this question."
            )

        parts = [known] if known else []
        for action, observation in zip(actions, observations, strict=False):
            observation = observation.strip()
            if action == "search_docs":
                query = set(terms(question_text))
                cleaned = [re.sub(r"^\[\d+\]\s*(\([^)]*\)\s*)?", "", s) for s in sentences(observation)]
                best = max((s for s in cleaned if not s.startswith("#")), key=lambda s: _overlap(query, s), default="")
                if best:
                    parts.append(best)
            elif action == "calculator":
                parts.append(f"The calculation gives {observation}.")
            else:
                parts.append(f"The code printed: {observation}")
        thought = "The context already answers this." if known and not observations else "I have what I need."
        return f"Thought: {thought}\nFinal Answer: " + " ".join(parts)

    # ------------------------------------------------------------------ plan
    def _plan(self, user: str) -> str:
        question = _section(user, "Question") or user
        pieces = re.split(r"\?\s+|;\s+|\.\s+(?=[A-Z])|,?\s+(?:and then|then|and also|also)\s+", question)
        steps = [p.strip(" ?.") for p in pieces if len(p.strip(" ?.")) > 3]
        return json.dumps(steps[:5] or [question])

    def _synthesize(self, user: str) -> str:
        results = re.findall(r"^Result \d+: (.*)$", user, re.M)
        return " ".join(results) if results else "No results."

    # ----------------------------------------------------------------- judge
    def _judge(self, user: str) -> str:
        answer = _section(user, "Answer")
        context = _section(user, "Context")
        question = _section(user, "Question")
        if context:  # faithfulness: how much of the answer is supported by the context
            answer_terms = set(terms(re.sub(r"\[\d+\]", " ", answer)))
            support = len(answer_terms & set(terms(context))) / len(answer_terms) if answer_terms else 0.0
            label = "supported by" if support >= 0.8 else "only partly supported by"
            reason = f"{support:.0%} of the answer's content words are {label} the context."
            value = support
        else:  # relevance: does the answer address the question
            value = min(1.0, _overlap(set(terms(question)), answer) * 1.5)
            reason = f"The answer covers {value:.0%} of the question's key terms (scaled)."
        if "don't know" in answer.lower():
            value, reason = 0.0, "The answer declines to answer."
        return json.dumps({"score": max(1, min(5, round(1 + 4 * value))), "reason": reason})

    # ----------------------------------------------------------- interviewer
    def _interviewer(self, user: str) -> str:
        phases = [line.split(" - ", 1) for line in _section(user, "Phases").splitlines() if " - " in line]
        follow_ups = [line[2:] for line in _section(user, "Follow-ups").splitlines() if line.startswith("- ")]
        answers = re.findall(r"^Candidate: (.*)$", user, re.M)
        answered = sum(1 for answer in answers if len(answer.split()) >= 8)  # short answers do not advance
        if len(answers[-1].split()) < 8:
            return "Can you go a level deeper on that? Give me concrete numbers or name the component you would use."
        if answered < len(phases):  # the opening question covered phase 1
            title, prompt = phases[answered]
            name = re.sub(r"^\d+\.\s*", "", title).lower()
            return f"Let's move on to {name}. {prompt}"
        extra = answered - len(phases)
        if extra < len(follow_ups):
            return follow_ups[extra]
        return "What would you monitor in production, and what is the first thing that breaks at ten times the load?"

    def _feedback(self, user: str) -> str:
        phases = [line for line in _section(user, "Phases").splitlines() if line.strip()]
        checklist = re.findall(r"^(\d+)\. (.*)$", _section(user, "Checklist"), re.M)
        answers = re.findall(r"^Candidate: (.*)$", user, re.M)
        answers = [a for a in answers if len(a.split()) >= 8] or answers  # mirror the interviewer's pacing
        said = set(terms(" ".join(answers)))
        covered = [int(n) for n, item in checklist if _overlap(set(terms(item)), " ".join(answers)) >= 0.5]
        rows = []
        for index, title in enumerate(phases):
            words = len(answers[index].split()) if index < len(answers) else 0
            score = 1 if words == 0 else 2 if words < 15 else 3 if words < 40 else 4 if words < 80 else 5
            comment = (
                "Not discussed."
                if words == 0
                else "Too brief; state assumptions and numbers."
                if score <= 2
                else "Reasonable coverage; add trade-offs to go further."
                if score == 3
                else "Detailed answer."
            )
            rows.append({"title": title, "score": score, "comment": comment})
        ratio = len(covered) / len(checklist) if checklist else 0.0
        depth = sum(r["score"] for r in rows) / (5 * len(rows)) if rows else 0.0
        overall = max(1, min(5, round(1 + 4 * (0.6 * ratio + 0.4 * depth))))
        numbers = bool(re.search(r"\d", " ".join(answers)))
        strengths = []
        if numbers:
            strengths.append("You backed claims with numbers.")
        if len(answers) >= len(phases):
            strengths.append("You worked through every phase.")
        if said & {"tradeoff", "trade", "versus", "instead", "because"}:
            strengths.append("You explained why you chose one option over another.")
        improvements = [f"Cover: {item}" for n, item in checklist if int(n) not in covered][:4]
        if not numbers:
            improvements.insert(0, "Quantify: give QPS, storage and latency estimates.")
        return json.dumps(
            {
                "overall": overall,
                "summary": f"You covered {len(covered)} of {len(checklist)} checklist points across {len(answers)} answers. "
                "This offline mock model grades by keyword overlap and answer length; use a real model for nuanced feedback.",
                "phases": rows,
                "covered": covered,
                "strengths": strengths or ["You attempted the problem."],
                "improvements": improvements or ["Go deeper on failure modes and monitoring."],
            }
        )

    # ------------------------------------------------------------ code coach
    def _review(self, user: str) -> str:
        from .coach import static_review  # local import: coach imports this module

        code = (re.search(r"```python\n(.*?)```", user, re.S) or [None, ""])[1]
        shape = static_review(code)
        result = _section(user, "Test result")
        status = result.split(":", 1)[0]
        reference = _section(user, "Reference complexity")
        issues = list(shape["notes"]) if status != "passed" else []
        if status == "failed":
            issues.insert(
                0,
                "Some tests fail. Trace the first failing test by hand and check empty input, one element and duplicates.",
            )
        elif status == "timeout":
            issues.insert(
                0, "The run hit the time limit: look for a loop whose condition never changes or an exponential search."
            )
        elif status in {"error", "crash"}:
            issues.insert(0, "The code raised an error before finishing; read the last line of the traceback first.")
        suggestions = [f"Compare with the reference complexity: {reference}"] if reference else []
        if status == "passed":
            suggestions += [str(note) for note in shape["notes"]]
            suggestions.append("Say the complexity out loud and name one edge case you handled.")
        summary = {
            "passed": "All tests pass.",
            "failed": "The approach runs but gives wrong answers on some tests.",
            "timeout": "The submission is too slow or does not terminate.",
        }.get(status, "The submission does not run to completion.")
        if status == "timeout":
            shape = {
                **shape,
                "time": "Unknown: the run did not finish, so the structure-based estimate is not meaningful",
            }
        return json.dumps(
            {
                "summary": summary
                + " Complexity below is estimated from the code's structure by the offline mock model.",
                "time": shape["time"],
                "space": shape["space"],
                "issues": issues,
                "suggestions": suggestions,
            }
        )

    def _hint(self, user: str) -> str:
        hints = re.findall(r"^\d+\. (.*)$", _section(user, "Author hints"), re.M)
        given = int((re.search(r"Hints already given: (\d+)", user) or [0, 0])[1])
        if given < len(hints):
            return hints[given]
        return "You have seen every hint. Trace the first failing test by hand, line by line, before revealing the solution."

    # ---------------------------------------------------------------- rerank
    def _rerank(self, user: str) -> str:
        query = set(terms(_section(user, "Question")))
        passages = _CONTEXT_BLOCK.findall(_section(user, "Passages"))
        ranked = sorted(passages, key=lambda p: (-_overlap(query, p[1]), int(p[0])))
        return json.dumps([int(number) for number, _ in ranked])


# ------------------------------------------------------------------ factory
def available_providers() -> list[dict[str, Any]]:
    """Providers the UI may offer, with whether each is configured."""
    return [
        {
            "id": "nvidia",
            "label": "NVIDIA API Catalog",
            "configured": bool(os.environ.get("NVIDIA_API_KEY")),
            "model": os.environ.get("NVIDIA_MODEL") or NVIDIA_DEFAULT_MODEL,
        },
        {
            "id": "openai",
            "label": "OpenAI-compatible endpoint",
            "configured": bool(os.environ.get("OPENAI_API_KEY")),
            "model": os.environ.get("OPENAI_MODEL") or OPENAI_DEFAULT_MODEL,
        },
        {"id": "mock", "label": "Offline mock model", "configured": True, "model": "mock-extractive"},
    ]


def default_provider() -> str:
    chosen = os.environ.get("LLM_PROVIDER", "auto").lower()
    if chosen != "auto":
        return chosen
    return next(p["id"] for p in available_providers() if p["configured"])


def get_llm(provider: str | None = None, model: str | None = None) -> LLM:
    provider = (provider or default_provider()).lower()
    model = model or os.environ.get("LLM_MODEL") or None
    if provider == "mock":
        return MockLLM()
    if provider == "nvidia":
        key = os.environ.get("NVIDIA_API_KEY")
        if not key:
            raise LLMError("NVIDIA_API_KEY is not set")
        return OpenAICompatibleLLM(
            base_url=os.environ.get("NVIDIA_BASE_URL", NVIDIA_BASE_URL),
            api_key=key,
            model=model or os.environ.get("NVIDIA_MODEL") or NVIDIA_DEFAULT_MODEL,
            provider="nvidia",
        )
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        return OpenAICompatibleLLM(
            base_url=os.environ.get("OPENAI_BASE_URL", OPENAI_BASE_URL),
            api_key=key,
            model=model or os.environ.get("OPENAI_MODEL") or OPENAI_DEFAULT_MODEL,
            provider="openai",
        )
    raise LLMError(f"unknown provider: {provider}")


def parse_json(text: str) -> Any:
    """Pull the first JSON object or array out of a model reply."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    decoder = json.JSONDecoder()
    for match in re.finditer(r"[\[{]", text):
        try:
            return decoder.raw_decode(text[match.start() :])[0]
        except json.JSONDecodeError:
            continue
    raise ValueError(f"no JSON found in model reply: {text[:120]!r}")
