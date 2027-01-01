"""Tools the agent can call. Each takes one string and returns one string."""

from __future__ import annotations

import ast
import math
import operator
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..dsa.runner import run_python
from .rag import RagConfig, RagPipeline


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    run: Callable[[str], str]


_BINARY: dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY: dict[type, Callable[[Any], Any]] = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCTIONS: dict[str, Callable[..., Any]] = {
    "sqrt": math.sqrt,
    "log": math.log,
    "log2": math.log2,
    "log10": math.log10,
    "ceil": math.ceil,
    "floor": math.floor,
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
}
_CONSTANTS = {"pi": math.pi, "e": math.e}


def _evaluate(node: ast.AST) -> Any:
    if isinstance(node, ast.Expression):
        return _evaluate(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        left, right = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 200 or abs(left) > 1e6):
            raise ValueError("exponent too large")
        return _BINARY[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_evaluate(node.operand))
    if isinstance(node, ast.Name) and node.id in _CONSTANTS:
        return _CONSTANTS[node.id]
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FUNCTIONS
        and not node.keywords
    ):
        return _FUNCTIONS[node.func.id](*[_evaluate(a) for a in node.args])
    raise ValueError("only numbers, + - * / // % ** and a few math functions are allowed")


def calculate(expression: str) -> str:
    """Evaluate arithmetic by walking the syntax tree; nothing is ever executed."""
    expression = expression.strip().strip("`").replace("^", "**").replace(",", "")
    if len(expression) > 200:
        return "Error: expression too long"
    try:
        value = _evaluate(ast.parse(expression, mode="eval"))
    except ZeroDivisionError:
        return "Error: division by zero"
    except (SyntaxError, ValueError, TypeError, OverflowError) as exc:
        return f"Error: {exc}"
    if isinstance(value, float):
        value = round(value, 10)
        if value == int(value) and abs(value) < 1e15:
            value = int(value)
    return str(value)


def run_code(code: str) -> str:
    code = code.strip()
    if code.startswith("```"):
        code = "\n".join(line for line in code.splitlines() if not line.startswith("```"))
    result = run_python(code, timeout=5)
    if result["timed_out"]:
        return "Error: timed out"
    output = (result["stdout"] + (("\n" + result["stderr"]) if result["stderr"] else "")).strip()
    return output[:1500] or "(no output)"


def build_tools(pipeline: RagPipeline, config: RagConfig | None = None) -> list[Tool]:
    config = config or RagConfig()

    def search_docs(query: str) -> str:
        hits = pipeline.retrieve(query.strip(), config)
        if not hits:
            return "No matching passages."
        titles = {d.id: d.title for d in pipeline.documents}
        return "\n".join(
            f"[{i}] ({titles.get(h.chunk.doc_id, h.chunk.doc_id)}) {h.chunk.text}" for i, h in enumerate(hits, 1)
        )

    return [
        Tool(
            "search_docs",
            "Search the loaded documents. Input: a search query. Returns the most relevant passages.",
            search_docs,
        ),
        Tool(
            "calculator",
            "Evaluate an arithmetic expression such as (49 * 12) / 3. Input: the expression only.",
            calculate,
        ),
        Tool(
            "python",
            "Run a short Python script and return what it prints. Input: the code. No network, 5 second limit.",
            run_code,
        ),
    ]
