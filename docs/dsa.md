# DSA guide

## The problem bank

43 problems across 12 topics, in `learning_hub/dsa/problems.py`:

| Topic | Problems | Topic | Problems |
| --- | --- | --- | --- |
| Arrays | 4 | Linked List | 3 |
| Hashing | 4 | Trees | 4 |
| Two Pointers | 3 | Graphs | 4 |
| Sliding Window | 2 | Heaps | 3 |
| Stack | 3 | Dynamic Programming | 6 |
| Binary Search | 3 | Backtracking | 4 |

Each problem has a statement, a starter function, hints, hidden tests, a reference solution and a complexity note.

## How to practise

1. Read the statement and restate it in your own words.
2. Write a brute-force idea first, then look for the pattern named by the topic.
3. Press **Run tests**. Only the first test is shown in full; the others report pass or fail so you cannot hard-code answers.
4. Stuck for 20 minutes? Open one hint. Revealing the full solution is allowed, but the problem then comes back for review sooner.
5. After passing, say the time and space complexity out loud before reading the note.

## AI coach

Each problem page has an **AI coach** panel that works on the code currently in the editor:

- **Review my code** runs the tests and returns a summary, time and space complexity, issues and suggestions. It does not count as an attempt and does not change your review schedule.
- **Hint for my code** gives one hint at a time, aimed at where your code is now. It never writes the fix for you.

With a real model ([providers](llm-providers.md)) the feedback is specific to your code. The offline mock model estimates complexity from the shape of the code (loop nesting, sorting, recursion, hashing) and replays the authored hints in order (the later ones are deliberately more direct), so treat its output as a rough guide. The logic is in `learning_hub/ai/coach.py`.

## The judge

`learning_hub/dsa/runner.py` writes your code to a temporary directory and runs it in a child Python process with:

- isolated mode (`python -I`) and a minimal environment
- CPU time, address space and file size limits (`resource.setrlimit`)
- its own session, and a wall-clock timeout that kills it
- a random marker on the result line, so printed output cannot fake a result

Linked-list and tree problems take and return plain lists; the harness converts them to `ListNode` / `TreeNode` (level order, `None` for a missing child).

Result statuses: `passed`, `failed`, `error` (your code raised on import), `timeout`, `crash` (killed by a limit).

```python
from learning_hub.dsa.problems import get_problem
from learning_hub.dsa.runner import run_submission

result = run_submission(get_problem("two-sum"), "def two_sum(nums, target):\n    return [0, 1]\n")
print(result["status"], result["passed_count"], "/", result["total"])
```

## Spaced repetition

`learning_hub/dsa/progress.py` implements a small SM-2 variant.

| Grade | When | Next interval |
| --- | --- | --- |
| `again` | You failed a problem already in the queue | 1 day, streak reset, ease lowered |
| `hard` | Solved after viewing the solution | Grows slowly, ease lowered slightly |
| `good` | Solved unaided | 1 day, 3 days, then interval × ease |
| `easy` | You grade it easy in the review queue | Like good, with a bonus |

A problem enters the queue the first time you solve it. The **Review queue** tab lists what is due; re-solve it, then grade yourself.

## Add a problem

Append a `_p(...)` entry to `PROBLEMS` in `learning_hub/dsa/problems.py`:

```python
_p(
    id="contains-duplicate",
    title="Contains Duplicate",
    topic="Hashing",  # one of TOPICS
    difficulty="Easy",  # Easy, Medium or Hard
    statement="Return True if any value appears at least twice in nums.",
    function="contains_duplicate",
    starter="def contains_duplicate(nums):\n    pass\n",
    hints=["What structure answers 'have I seen this?' in O(1)?"],
    solution="def contains_duplicate(nums):\n    return len(set(nums)) != len(nums)\n",
    complexity="O(n) time, O(n) space.",
    tests=[([[1, 2, 3, 1]], True), ([[1, 2, 3]], False), ([[]], False)],
)
```

- `tests` is a list of `(arguments, expected)`; arguments is always a list, one item per parameter.
- `compare="unordered"` ignores order; `"unordered_nested"` also ignores order inside each inner list.
- For linked lists or trees set `arg_types=["linked_list"]` or `["tree"]` and `ret_type` the same way; use `""` for plain values.

Then run `pytest tests/test_dsa.py`. The suite runs every reference solution against its own tests, so a wrong expected value fails immediately.
