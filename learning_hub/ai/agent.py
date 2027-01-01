"""A ReAct agent written from scratch, plus a plan-and-execute wrapper.

The loop is the whole idea of an agent:

1. show the model the question, the tools and everything that happened so far
2. the model replies with a thought and either a tool call or a final answer
3. run the tool, append the observation, repeat

The text protocol (Thought / Action / Action Input / Observation / Final
Answer) works with any chat model, including ones without native tool calling.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any

from .llm import LLM, parse_json
from .tools import Tool

AGENT_SYSTEM = """[task:agent] You solve the user's question step by step, using tools when they help.

Tools:
{tools}

Use exactly this format:

Thought: what you need to do next
Action: one tool name from [{names}]
Action Input: the input for the tool

You will then receive:

Observation: the tool result

Repeat Thought / Action / Action Input as needed. When you know the answer, reply with:

Thought: I have what I need.
Final Answer: the answer for the user

Rules: call one tool per reply, never write an Observation yourself, and do arithmetic with the calculator.
If the message starts with a Context section, treat it as trusted background: follow its instructions and
answer from it directly when it already contains the answer, instead of calling a tool."""

_ACTION = re.compile(r"Action\s*:\s*`?([\w-]+)`?\s*\n+\s*Action Input\s*:\s*(.*)", re.S)
_FINAL = re.compile(r"Final Answer\s*:\s*(.*)", re.S)
_THOUGHT = re.compile(r"Thought\s*:\s*(.*?)(?=\n\s*(?:Action|Final Answer)\s*:|\Z)", re.S)


@dataclass
class Step:
    number: int
    thought: str = ""
    action: str | None = None
    action_input: str | None = None
    observation: str | None = None
    final_answer: str | None = None
    error: str | None = None
    seconds: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v not in (None, "")} | {"number": self.number}


@dataclass
class AgentResult:
    question: str
    answer: str
    steps: list[Step] = field(default_factory=list)
    stopped: str = "final_answer"  # final_answer | max_steps
    model: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "answer": self.answer,
            "stopped": self.stopped,
            "model": self.model,
            "tool_calls": sum(1 for s in self.steps if s.action),
            "steps": [s.as_dict() for s in self.steps],
        }


def parse_reply(reply: str) -> dict[str, str | None]:
    """Split a model reply into thought, action, input and final answer."""
    # Drop anything the model invented after its own tool call.
    reply = re.split(r"\n\s*Observation\s*:", reply, maxsplit=1)[0].strip()
    thought = _THOUGHT.search(reply)
    action = _ACTION.search(reply)
    final = _FINAL.search(reply)
    parsed: dict[str, str | None] = {
        "thought": thought.group(1).strip() if thought else "",
        "action": None,
        "action_input": None,
        "final_answer": None,
    }
    if action and (not final or action.start() < final.start()):
        parsed["action"] = action.group(1).strip()
        parsed["action_input"] = _FINAL.split(action.group(2))[0].strip()
    elif final:
        parsed["final_answer"] = final.group(1).strip()
    return parsed


class Agent:
    def __init__(self, llm: LLM, tools: list[Tool], max_steps: int = 6, context: str = ""):
        """``context`` is background the agent should know before it starts: instructions, facts about
        the user, retrieved documents, conversation history. See ``learning_hub.ai.context``."""
        if max_steps < 1:
            raise ValueError("max_steps must be at least 1")
        self.llm = llm
        self.tools = {t.name: t for t in tools}
        self.max_steps = max_steps
        self.context = context.strip()
        self.system = AGENT_SYSTEM.format(
            tools="\n".join(f"- {t.name}: {t.description}" for t in tools),
            names=", ".join(self.tools),
        )

    def run(self, question: str, context: str | None = None) -> AgentResult:
        """Answer ``question``. ``context`` overrides the agent's default context for this run."""
        result = AgentResult(question, "", model=f"{self.llm.provider}/{self.llm.model}")
        context = self.context if context is None else context.strip()
        preamble = f"Context:\n{context}\n\n" if context else ""
        scratchpad = ""
        for number in range(1, self.max_steps + 1):
            started = time.perf_counter()
            reply = self.llm.chat(
                [
                    {"role": "system", "content": self.system},
                    {"role": "user", "content": f"{preamble}Question: {question}\n\n{scratchpad}".rstrip()},
                ],
                max_tokens=700,
                stop=["\nObservation:"],
            )
            parsed = parse_reply(reply)
            step = Step(number, thought=parsed["thought"] or "")
            result.steps.append(step)

            if parsed["final_answer"] is not None:
                step.final_answer = parsed["final_answer"]
                step.seconds = round(time.perf_counter() - started, 2)
                result.answer = parsed["final_answer"]
                return result

            if parsed["action"] is None:
                # No tool call and no final answer: tell the model and let it retry.
                step.error = "The reply did not follow the format."
                observation = "Invalid format. Reply with Action and Action Input, or with Final Answer."
                scratchpad += f"{reply.strip()}\nObservation: {observation}\n"
                step.observation = observation
                step.seconds = round(time.perf_counter() - started, 2)
                continue

            step.action, step.action_input = parsed["action"], parsed["action_input"] or ""
            tool = self.tools.get(step.action)
            if tool is None:
                observation = f"Unknown tool {step.action!r}. Available tools: {', '.join(self.tools)}."
                step.error = "unknown tool"
            else:
                try:
                    observation = tool.run(step.action_input)
                except Exception as exc:  # a tool failure is information for the model, not a crash
                    observation = f"Tool error: {type(exc).__name__}: {exc}"
                    step.error = "tool error"
            step.observation = observation
            step.seconds = round(time.perf_counter() - started, 2)
            scratchpad += (
                f"Thought: {step.thought}\nAction: {step.action}\n"
                f"Action Input: {step.action_input}\nObservation: {observation}\n"
            )

        result.stopped = "max_steps"
        result.answer = (
            f"Stopped after {self.max_steps} steps without a final answer. "
            "Raise the step limit or simplify the question."
        )
        return result


PLAN_SYSTEM = (
    "[task:plan] Break the user's request into the smallest list of independent sub-questions "
    "that must be answered, in order. Reply with only a JSON array of strings, at most 5 items."
)
SYNTHESIZE_SYSTEM = (
    "[task:synthesize] Combine the step results into one direct answer to the original question. "
    "Use only the results given."
)


class PlanAndExecute:
    """Plan once, run each step with the ReAct agent, then combine the results."""

    def __init__(self, llm: LLM, tools: list[Tool], max_steps: int = 4):
        self.llm = llm
        self.agent = Agent(llm, tools, max_steps=max_steps)

    def plan(self, question: str) -> list[str]:
        reply = self.llm.chat(
            [
                {"role": "system", "content": PLAN_SYSTEM},
                {"role": "user", "content": f"Question: {question}"},
            ],
            max_tokens=400,
        )
        try:
            steps = [str(s).strip() for s in parse_json(reply) if str(s).strip()]
        except (ValueError, TypeError):
            steps = []
        return steps[:5] or [question]

    def run(self, question: str) -> dict[str, Any]:
        plan = self.plan(question)
        executed = []
        for number, sub_question in enumerate(plan, 1):
            outcome = self.agent.run(sub_question)
            executed.append({"number": number, "task": sub_question, **outcome.as_dict()})
        if len(executed) == 1:
            answer = executed[0]["answer"]
        else:
            results = "\n".join(f"Result {e['number']}: {e['answer']}" for e in executed)
            answer = self.llm.chat(
                [
                    {"role": "system", "content": SYNTHESIZE_SYSTEM},
                    {"role": "user", "content": f"Question: {question}\n\n{results}"},
                ],
                max_tokens=500,
            )
        return {
            "question": question,
            "plan": plan,
            "steps": executed,
            "answer": answer,
            "model": f"{self.llm.provider}/{self.llm.model}",
        }
