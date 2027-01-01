"""Judge a solution against a problem's hidden tests, the way the web app does.

Run:  python examples/01_dsa_runner.py
"""

from learning_hub.dsa.problems import get_problem, list_problems
from learning_hub.dsa.runner import run_submission

problem = get_problem("two-sum")
print(f"{problem.title} [{problem.topic}, {problem.difficulty}]")
print(problem.statement, "\n")

attempts = {
    "brute force": """
def two_sum(nums, target):
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            if nums[i] + nums[j] == target:
                return [i, j]
""",
    "off by one": """
def two_sum(nums, target):
    seen = {}
    for i, x in enumerate(nums):
        if target - x in seen:
            return [seen[target - x], i + 1]
        seen[x] = i
""",
    "never returns": """
def two_sum(nums, target):
    while True:
        pass
""",
}

for name, code in attempts.items():
    result = run_submission(problem, code, timeout=2)
    print(f"{name:14} -> {result['status']:8} {result['passed_count']}/{result['total']} tests, {result['seconds']}s")
    first = result["cases"][0] if result["cases"] else None
    if first and not first["passed"]:
        print(f"{'':18}first test: expected {first['expected']}, got {first.get('actual', first.get('error'))}")

print("\nEvery reference solution is checked the same way:")
for problem in list_problems(topic="Graphs"):
    status = run_submission(problem, problem.solution)["status"]
    print(f"  {problem.id:28} {status}")
