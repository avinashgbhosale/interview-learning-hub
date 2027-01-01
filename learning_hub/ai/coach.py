"""LLM coaching: a system design interviewer and a DSA code reviewer.

Both are thin prompt wrappers. The model gets the reference material (the
case's checklist, the problem's hints) so its feedback is anchored to what a
strong answer contains rather than to its own taste.
"""

from __future__ import annotations

import ast
import re
from typing import Any

from .llm import LLM, parse_json

MAX_TURNS = 12  # candidate answers per interview

INTERVIEWER_SYSTEM = """[task:interviewer] You are a senior engineer running a system design interview.
Ask exactly ONE short question about ONE topic at a time (at most three sentences). Follow the phases in order, but react to
what the candidate just said: probe vague claims, ask for numbers, and challenge risky choices.
Never explain the solution or list what is missing; that comes in the feedback afterwards.
Do not join several questions with "and", and do not repeat a question the candidate already answered.
Reply with the question only."""

FEEDBACK_SYSTEM = """[task:feedback] You are a senior engineer writing feedback after a system design interview.
Judge only what the candidate actually said in the transcript. Be specific and direct.
Reply with JSON only:
{"overall": 1-5, "summary": "two sentences",
 "phases": [{"title": "...", "score": 1-5, "comment": "one sentence"}],
 "covered": [numbers of the checklist points the candidate covered],
 "strengths": ["..."], "improvements": ["..."]}
Include every phase exactly once and in order. Score a phase 1 if it was not discussed.
Keep "covered" consistent with your comments: if you credit the candidate for something, include its checklist number."""

REVIEW_SYSTEM = """[task:review] You are a code reviewer helping someone prepare for coding interviews.
Review their Python submission. Reply with JSON only:
{"summary": "one or two sentences", "time": "O(...) and why", "space": "O(...) and why",
 "issues": ["correctness or edge-case problems, most important first"],
 "suggestions": ["concrete improvements to approach, complexity or readability"]}
If the submission does not pass yet, point at the cause without writing the corrected code."""

HINT_SYSTEM = """[task:hint] You are a coding interview coach. Give ONE hint of at most two sentences that
moves the candidate forward from their current code. Do not write code. Never describe the whole
algorithm, however many hints were already given: name at most one idea or one thing to look at.
Prefer a question that makes them notice the problem themselves. Reply with the hint only."""

VERDICTS = {5: "Strong hire", 4: "Hire", 3: "Borderline", 2: "Needs another pass", 1: "Needs another pass"}


def _clip(value: Any, low: int = 1, high: int = 5) -> int:
    try:
        return max(low, min(high, int(round(float(value)))))
    except (TypeError, ValueError):
        return low


def _strings(value: Any, limit: int = 6) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    return [str(v).strip() for v in value if str(v).strip()][:limit]


def _ask_json(llm: LLM, system: str, prompt: str, required: str, max_tokens: int) -> tuple[dict[str, Any] | None, str]:
    """Ask for a JSON object containing ``required``. Retry once, because real models sometimes
    return an empty or cut-off reply; a cut-off reply must not be mistaken for a complete one."""
    reply = ""
    for _ in range(2):
        reply = llm.chat(
            [{"role": "system", "content": system}, {"role": "user", "content": prompt}], max_tokens=max_tokens
        )
        try:
            data = parse_json(reply)
        except ValueError:
            continue
        if isinstance(data, dict) and data.get(required):
            return data, reply
    return None, reply


def _transcript(history: list[dict[str, str]]) -> str:
    lines = [
        f"{'Interviewer' if turn['role'] == 'interviewer' else 'Candidate'}: {turn['text'].strip()}" for turn in history
    ]
    return "\n".join(lines) if lines else "(nothing yet)"


def candidate_turns(history: list[dict[str, str]]) -> int:
    return sum(1 for turn in history if turn["role"] == "candidate")


# ------------------------------------------------------------ interviewer
def interview_turn(
    llm: LLM, case: dict[str, Any], phases: list[dict[str, Any]], history: list[dict[str, str]]
) -> dict[str, Any]:
    """Return the interviewer's next question, or ``done`` once the interview is over."""
    answered = candidate_turns(history)
    if answered >= MAX_TURNS:
        return {"message": "That is all the time we have. Let's go to feedback.", "done": True, "turn": answered}
    if not history:  # the opening is fixed so every interview starts the same way
        opening = f"{case['prompt']} Start by clarifying the requirements: what is in scope, and what scale should we design for?"
        return {"message": opening, "done": False, "turn": 0}
    prompt = (
        f"Problem: {case['prompt']}\n\n"
        "Phases:\n" + "\n".join(f"{p['title']} - {p['prompt']}" for p in phases) + "\n\n"
        "Follow-ups:\n" + "\n".join(f"- {q}" for q in case["follow_ups"]) + "\n\n"
        f"Transcript:\n{_transcript(history)}\n\n"
        f"Answers so far: {answered} of at most {MAX_TURNS}\n\n"
        "Next question:"
    )
    message = ""
    for _ in range(2):  # real models occasionally return an empty reply
        reply = llm.chat(
            [{"role": "system", "content": INTERVIEWER_SYSTEM}, {"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=400,
        )
        message = re.sub(r"^(Interviewer|Next question)\s*:\s*", "", reply.strip(), flags=re.I).strip()
        if message:
            break
    message = (
        message or "Go one level deeper on your last point: what would you build, and what breaks first as load grows?"
    )
    return {"message": message, "done": False, "turn": answered}


def interview_feedback(
    llm: LLM, case: dict[str, Any], phases: list[dict[str, Any]], history: list[dict[str, str]]
) -> dict[str, Any]:
    """Grade a finished interview against the phases and the case's checklist."""
    checklist = case["checklist"]
    prompt = (
        f"Problem: {case['prompt']}\n\n"
        "Phases:\n" + "\n".join(p["title"] for p in phases) + "\n\n"
        "Checklist:\n" + "\n".join(f"{n}. {item}" for n, item in enumerate(checklist, 1)) + "\n\n"
        f"Transcript:\n{_transcript(history)}\n\n"
        "Feedback:"
    )
    data, reply = _ask_json(llm, FEEDBACK_SYSTEM, prompt, "phases", 2500)
    if data is None or not isinstance(data["phases"], list):
        return {"parsed": False, "summary": reply.strip()[:2000], "model": f"{llm.provider}/{llm.model}"}

    given = {}
    for item in data.get("phases") or []:
        if isinstance(item, dict):
            given[re.sub(r"^\d+\.\s*", "", str(item.get("title", ""))).strip().lower()] = item
    phase_rows = []
    for phase in phases:
        item = given.get(re.sub(r"^\d+\.\s*", "", phase["title"]).strip().lower(), {})
        phase_rows.append(
            {
                "title": phase["title"],
                "score": _clip(item.get("score", 1)),
                "comment": str(item.get("comment", "Not discussed.")),
            }
        )
    covered = sorted(
        {int(n) - 1 for n in data.get("covered") or [] if str(n).strip().isdigit() and 1 <= int(n) <= len(checklist)}
    )
    overall = _clip(data.get("overall", round(sum(p["score"] for p in phase_rows) / len(phase_rows))))
    return {
        "parsed": True,
        "overall": overall,
        "verdict": VERDICTS[overall],
        "summary": str(data.get("summary", "")).strip(),
        "phases": phase_rows,
        "covered": [checklist[i] for i in covered],
        "missed": [item for i, item in enumerate(checklist) if i not in covered],
        "score": len(covered),
        "total": len(checklist),
        "strengths": _strings(data.get("strengths")),
        "improvements": _strings(data.get("improvements")),
        "model": f"{llm.provider}/{llm.model}",
    }


# ------------------------------------------------------------ code review
def _result_text(result: dict[str, Any]) -> str:
    lines = [f"{result['status']}: {result['passed_count']} of {result['total']} tests passed"]
    if result.get("error"):
        lines.append(f"error: {str(result['error'])[-600:]}")
    for case in result.get("cases", []):
        if not case["passed"] and "args" in case:  # only the first test carries details
            lines.append(
                f"first failing test: args={case['args']} expected={case.get('expected')} got={case.get('actual', case.get('error'))}"
            )
            break
    return "\n".join(lines)


def _problem_text(problem: Any) -> str:
    return f"Problem: {problem.title} ({problem.topic}, {problem.difficulty})\n{problem.statement}"


def review_code(llm: LLM, problem: Any, code: str, result: dict[str, Any]) -> dict[str, Any]:
    prompt = (
        f"{_problem_text(problem)}\n\n"
        f"Reference complexity: {problem.complexity}\n\n"
        f"Test result:\n{_result_text(result)}\n\n"
        f"Submission:\n```python\n{code.strip()}\n```\n\n"
        "Review:"
    )
    data, reply = _ask_json(llm, REVIEW_SYSTEM, prompt, "summary", 1500)
    base = {"status": result["status"], "model": f"{llm.provider}/{llm.model}"}
    if data is None:
        return {**base, "parsed": False, "summary": reply.strip()[:2000]}
    return {
        **base,
        "parsed": True,
        "summary": str(data.get("summary", "")).strip(),
        "time": str(data.get("time", "")).strip(),
        "space": str(data.get("space", "")).strip(),
        "issues": _strings(data.get("issues")),
        "suggestions": _strings(data.get("suggestions")),
    }


def next_hint(llm: LLM, problem: Any, code: str, result: dict[str, Any], given: int = 0) -> dict[str, Any]:
    """A hint tailored to the current code. ``given`` counts hints already shown."""
    prompt = (
        f"{_problem_text(problem)}\n\n"
        "Author hints:\n" + "\n".join(f"{n}. {hint}" for n, hint in enumerate(problem.hints, 1)) + "\n\n"
        f"Hints already given: {given} (give a different hint from the earlier ones)\n\n"
        f"Test result:\n{_result_text(result)}\n\n"
        f"Submission:\n```python\n{code.strip()}\n```\n\n"
        "Hint:"
    )
    reply = llm.chat(
        [{"role": "system", "content": HINT_SYSTEM}, {"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=500,
    )
    hint = re.sub(r"^Hint\s*:\s*", "", reply.strip(), flags=re.I)
    hint = hint or "Trace the first failing test by hand and note where your code's state differs from what you expect."
    return {"hint": hint, "given": given + 1, "model": f"{llm.provider}/{llm.model}"}


# ------------------------------------------------- static complexity guess
class _Shape(ast.NodeVisitor):
    """Rough structural facts about a submission, used by the offline mock reviewer."""

    def __init__(self) -> None:
        self.depth = self.max_depth = 0
        self.functions: list[str] = []
        self.recursive = self.sorts = self.hashing = self.heap = self.halving = self.memo = False

    def _loop(self, node: ast.AST) -> None:
        self.depth += 1
        self.max_depth = max(self.max_depth, self.depth)
        self.generic_visit(node)
        self.depth -= 1

    visit_For = visit_While = visit_ListComp = visit_SetComp = visit_DictComp = visit_GeneratorExp = _loop

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.functions.append(node.name)
        if any(isinstance(d, ast.Name | ast.Attribute) and "cache" in ast.unparse(d) for d in node.decorator_list):
            self.memo = True
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        name = ast.unparse(node.func)
        tail = name.rsplit(".", 1)[-1]
        if tail in self.functions:
            self.recursive = True
        if tail in {"sort", "sorted"}:
            self.sorts = True
        if tail in {"set", "dict", "defaultdict", "Counter"}:
            self.hashing = True
        if name.startswith("heapq."):
            self.heap = True
        self.generic_visit(node)

    def visit_Dict(self, node: ast.Dict) -> None:
        self.hashing = True
        self.generic_visit(node)

    visit_Set = visit_Dict

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if (
            isinstance(node.op, ast.FloorDiv | ast.RShift)
            and isinstance(node.right, ast.Constant)
            and node.right.value in (1, 2)
        ):
            self.halving = True
        self.generic_visit(node)


def static_review(code: str) -> dict[str, str | list[str]]:
    """Guess complexity from the syntax tree. Deliberately simple and explainable."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return {
            "time": "Unknown",
            "space": "Unknown",
            "notes": [f"The code does not parse: {exc.msg} on line {exc.lineno}."],
        }
    shape = _Shape()
    shape.visit(tree)
    notes: list[str] = []
    if shape.recursive and not shape.memo:
        time = "Depends on the recursion: each call that branches twice without memoisation doubles the work"
        notes.append("The function calls itself. Check the depth for large inputs and whether sub-problems repeat.")
    elif shape.max_depth >= 3:
        time = f"About O(n^{shape.max_depth}): {shape.max_depth} nested loops"
    elif shape.max_depth == 2:
        time = "About O(n^2): two nested loops"
    elif shape.max_depth == 1 and shape.halving and not shape.sorts:
        time = "About O(log n): one loop that halves the search range"
    elif shape.sorts:
        time = "About O(n log n): dominated by sorting"
    elif shape.heap:
        time = "About O(n log k): one pass with heap operations"
    elif shape.max_depth == 1:
        time = "About O(n): a single pass"
    else:
        time = "About O(1): no loops or recursion"
    if shape.max_depth >= 2 and not shape.recursive:
        notes.append(
            "Nested loops are the first thing an interviewer will ask you to remove. Can a hash map, two pointers or sorting replace the inner loop?"
        )
    if shape.hashing or shape.memo:
        space = "About O(n): a hash-based structure or cache grows with the input"
    elif shape.recursive:
        space = "O(depth) for the call stack"
    elif shape.sorts or shape.heap:
        space = "O(n) in the worst case for the sorted copy or heap"
    else:
        space = "About O(1) extra space"
    return {"time": time, "space": space, "notes": notes}
