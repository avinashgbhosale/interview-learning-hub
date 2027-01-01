"""Run a submission against a problem's tests in a separate Python process.

The child process gets a wall-clock timeout plus CPU and memory limits, runs in
an empty temporary directory and starts with a minimal environment. That stops
runaway or accidental damage; it is not a security boundary against hostile
code. Run the app in Docker if you need real isolation.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from .problems import Problem

TIMEOUT_SECONDS = float(os.environ.get("LEARNING_HUB_RUN_TIMEOUT", "5"))
MEMORY_LIMIT_MB = int(os.environ.get("LEARNING_HUB_RUN_MEMORY_MB", "512"))
MAX_OUTPUT_CHARS = 4000

_HARNESS = r"""
import copy, io, json, sys, traceback, contextlib


class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next


class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right


def _trace():
    kind, exc, tb = sys.exc_info()
    frames = [f for f in traceback.extract_tb(tb) if f.filename == "submission.py"]
    head = ["Traceback (most recent call last):\n"] if frames else []
    return "".join(head + traceback.format_list(frames) + traceback.format_exception_only(kind, exc))


def _to_list(values):
    dummy = tail = ListNode()
    for v in values:
        tail.next = ListNode(v)
        tail = tail.next
    return dummy.next


def _from_list(node):
    out = []
    while node is not None:
        out.append(node.val)
        node = node.next
        if len(out) > 100000:
            raise ValueError("linked list is too long or contains a cycle")
    return out


def _to_tree(values):
    if not values:
        return None
    root = TreeNode(values[0])
    queue, i = [root], 1
    while queue and i < len(values):
        node = queue.pop(0)
        if values[i] is not None:
            node.left = TreeNode(values[i])
            queue.append(node.left)
        i += 1
        if i < len(values) and values[i] is not None:
            node.right = TreeNode(values[i])
            queue.append(node.right)
        i += 1
    return root


def _from_tree(root):
    out, queue = [], [root]
    while queue:
        node = queue.pop(0)
        if node is None:
            out.append(None)
            continue
        out.append(node.val)
        queue.append(node.left)
        queue.append(node.right)
        if len(out) > 100000:
            raise ValueError("tree is too large or contains a cycle")
    while out and out[-1] is None:
        out.pop()
    return out


_IN = {"linked_list": _to_list, "tree": _to_tree}
_OUT = {"linked_list": _from_list, "tree": _from_tree}


def _main():
    spec = json.load(open(sys.argv[1]))
    marker = spec["marker"]
    real_stdout = sys.stdout
    namespace = {"ListNode": ListNode, "TreeNode": TreeNode, "__name__": "submission"}
    results = []
    error = None
    load_out = io.StringIO()
    try:
        with contextlib.redirect_stdout(load_out):
            exec(compile(open(sys.argv[2]).read(), "submission.py", "exec"), namespace)
        fn = namespace.get(spec["function"])
        if not callable(fn):
            error = "Function %r is not defined." % spec["function"]
    except BaseException:
        error = _trace()
    if error is None:
        sys.setrecursionlimit(20000)
        for args in spec["args"]:
            args = copy.deepcopy(args)
            for i, kind in enumerate(spec["arg_types"]):
                if kind:
                    args[i] = _IN[kind](args[i])
            out = io.StringIO()
            entry = {}
            try:
                with contextlib.redirect_stdout(out):
                    value = fn(*args)
                if spec["ret_type"]:
                    value = _OUT[spec["ret_type"]](value)
                json.dumps(value)
                entry["value"] = value
            except TypeError as exc:
                if "JSON serializable" in str(exc):
                    entry["error"] = "Returned a value of unsupported type: %s" % type(value).__name__
                else:
                    entry["error"] = _trace()
            except BaseException:
                entry["error"] = _trace()
            entry["stdout"] = out.getvalue()[-2000:]
            results.append(entry)
    real_stdout.write(marker + json.dumps({"error": error, "results": results}) + "\n")
    real_stdout.flush()


_main()
"""


def _normalise(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return [_normalise(v) for v in value]
    return value


def _key(value: Any) -> str:
    return json.dumps(value, sort_keys=True)


def _same(actual: Any, expected: Any) -> bool:
    """Equality that does not let True pass for 1 or a tuple for a different list."""
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_same(a, e) for a, e in zip(actual, expected, strict=True))
        )
    if isinstance(expected, bool) or isinstance(actual, bool):
        return isinstance(actual, bool) and isinstance(expected, bool) and actual == expected
    return actual == expected


def check(actual: Any, expected: Any, compare: str = "exact") -> bool:
    actual, expected = _normalise(actual), _normalise(expected)
    if compare == "exact":
        return _same(actual, expected)
    if not isinstance(actual, list):
        return False
    if compare == "unordered_nested":
        if not all(isinstance(group, list) for group in actual):
            return False
        actual = [sorted(group, key=_key) for group in actual]
        expected = [sorted(group, key=_key) for group in expected]
    elif compare != "unordered":
        raise ValueError(f"unknown compare mode: {compare}")
    return _same(sorted(actual, key=_key), sorted(expected, key=_key))


def _limits() -> None:  # pragma: no cover - runs in the child process
    import resource

    cpu = int(TIMEOUT_SECONDS) + 1
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
    memory = MEMORY_LIMIT_MB * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    os.setsid()


def _clip(text: str) -> str:
    return text if len(text) <= MAX_OUTPUT_CHARS else text[-MAX_OUTPUT_CHARS:]


def run_python(code: str, timeout: float | None = None) -> dict[str, Any]:
    """Run a standalone script with the same limits and return its output."""
    timeout = timeout or TIMEOUT_SECONDS
    with tempfile.TemporaryDirectory(prefix="hub-run-") as tmp:
        script = Path(tmp) / "script.py"
        script.write_text(code)
        return _execute([str(script)], tmp, timeout)


def _execute(argv: list[str], cwd: str, timeout: float) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            [sys.executable, "-I", *argv],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8"},
            preexec_fn=_limits if os.name == "posix" else None,
        )
    except subprocess.TimeoutExpired:
        return {
            "timed_out": True,
            "stdout": "",
            "stderr": f"Timed out after {timeout:g}s",
            "returncode": None,
            "seconds": round(time.perf_counter() - started, 3),
        }
    return {
        "timed_out": False,
        "stdout": proc.stdout,
        "stderr": _clip(proc.stderr),
        "returncode": proc.returncode,
        "seconds": round(time.perf_counter() - started, 3),
    }


def run_submission(problem: Problem, code: str, timeout: float | None = None) -> dict[str, Any]:
    """Judge ``code`` against every test of ``problem``."""
    timeout = timeout or TIMEOUT_SECONDS
    marker = f"__HUB_{secrets.token_hex(8)}__"
    with tempfile.TemporaryDirectory(prefix="hub-run-") as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "harness.py").write_text(_HARNESS)
        (tmp_path / "submission.py").write_text(code)
        (tmp_path / "spec.json").write_text(
            json.dumps(
                {
                    "marker": marker,
                    "function": problem.function,
                    "args": [args for args, _ in problem.tests],
                    "arg_types": problem.arg_types,
                    "ret_type": problem.ret_type,
                }
            )
        )
        raw = _execute(["harness.py", "spec.json", "submission.py"], tmp, timeout)

    total = len(problem.tests)
    base = {"passed": False, "passed_count": 0, "total": total, "seconds": raw["seconds"], "cases": []}
    if raw["timed_out"]:
        return {**base, "status": "timeout", "error": f"Time limit exceeded ({timeout:g}s)."}

    payload = None
    for line in raw["stdout"].splitlines():
        if line.startswith(marker):
            try:
                payload = json.loads(line[len(marker) :])
            except json.JSONDecodeError:
                payload = None
    if payload is None:
        detail = raw["stderr"].strip() or "The process exited before reporting results."
        if raw["returncode"] is not None and raw["returncode"] < 0:
            detail = f"The process was killed (signal {-raw['returncode']}); CPU or memory limit hit."
        return {**base, "status": "crash", "error": detail}
    if payload["error"]:
        return {**base, "status": "error", "error": _clip(payload["error"])}

    cases = []
    passed_count = 0
    for index, ((args, expected), result) in enumerate(zip(problem.tests, payload["results"], strict=True)):
        ok = "error" not in result and check(result["value"], expected, problem.compare)
        passed_count += ok
        case: dict[str, Any] = {"index": index + 1, "passed": ok, "stdout": result.get("stdout", "")}
        # Only the first test is shown in full; the rest stay hidden so the
        # answer cannot be hard-coded from the output.
        if index == 0:
            case.update(args=args, expected=expected)
        if "error" in result:
            case["error"] = _clip(result["error"])
        elif index == 0:
            case["actual"] = result["value"]
        cases.append(case)
    passed = passed_count == total
    return {
        **base,
        "status": "passed" if passed else "failed",
        "passed": passed,
        "passed_count": passed_count,
        "cases": cases,
        "error": None,
    }
