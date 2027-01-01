from datetime import date

import pytest

from learning_hub.dsa.problems import DIFFICULTIES, PROBLEMS, TOPICS, get_problem, list_problems
from learning_hub.dsa.progress import MIN_EASE, Progress, schedule
from learning_hub.dsa.runner import check, run_python, run_submission


def test_bank_is_well_formed():
    assert len(PROBLEMS) >= 40
    assert len({p.id for p in PROBLEMS}) == len(PROBLEMS)
    assert {p.topic for p in PROBLEMS} == set(TOPICS)
    for problem in PROBLEMS:
        assert problem.difficulty in DIFFICULTIES
        assert problem.hints and problem.tests and problem.complexity
        assert f"def {problem.function}(" in problem.starter
        assert f"def {problem.function}(" in problem.solution


@pytest.mark.parametrize("problem", PROBLEMS, ids=lambda p: p.id)
def test_reference_solution_passes(problem):
    result = run_submission(problem, problem.solution)
    assert result["status"] == "passed", result


@pytest.mark.parametrize("problem", PROBLEMS[:6], ids=lambda p: p.id)
def test_starter_does_not_pass(problem):
    assert not run_submission(problem, problem.starter)["passed"]


def test_filters():
    assert all(p.topic == "Graphs" for p in list_problems(topic="Graphs"))
    assert all(p.difficulty == "Easy" for p in list_problems(difficulty="Easy"))
    assert get_problem("missing") is None


def test_wrong_answer_hides_later_tests():
    problem = get_problem("two-sum")
    result = run_submission(problem, "def two_sum(nums, target):\n    return [0, 1]\n")
    assert result["status"] == "failed"
    assert 0 < result["passed_count"] < result["total"]
    assert "expected" in result["cases"][0]
    assert all("expected" not in case for case in result["cases"][1:])


def test_syntax_error_and_exception_are_reported():
    problem = get_problem("two-sum")
    assert run_submission(problem, "def two_sum(:")["status"] == "error"
    result = run_submission(problem, "def two_sum(nums, target):\n    return nums[99]\n")
    assert result["status"] == "failed"
    assert "IndexError" in result["cases"][0]["error"]


def test_missing_function():
    result = run_submission(get_problem("two-sum"), "x = 1\n")
    assert result["status"] == "error"
    assert "two_sum" in result["error"]


def test_infinite_loop_times_out():
    result = run_submission(get_problem("two-sum"), "def two_sum(nums, target):\n    while True: pass\n", timeout=1)
    assert result["status"] in ("timeout", "crash")
    assert not result["passed"]


def test_submission_cannot_fake_the_result_marker():
    code = "import sys\nprint('__HUB_RESULT__' + '{}')\ndef two_sum(nums, target):\n    sys.exit(0)\n"
    assert not run_submission(get_problem("two-sum"), code)["passed"]


def test_run_python_captures_output():
    result = run_python("print(sum(range(5)))")
    assert result["stdout"].strip() == "10"
    assert run_python("while True: pass", timeout=1)["timed_out"]


def test_check_modes():
    assert check([1, 2], [1, 2])
    assert not check([2, 1], [1, 2])
    assert check([2, 1], [1, 2], "unordered")
    assert check([[2, 1], [3]], [[3], [1, 2]], "unordered_nested")
    assert not check([[1], [3]], [[3], [1, 2]], "unordered_nested")


def test_schedule_grows_and_resets():
    reps, interval, ease = schedule(0, 0, 2.5, "good")
    assert (reps, interval) == (1, 1)
    reps, interval, ease = schedule(reps, interval, ease, "good")
    assert interval == 3
    reps, longer, ease = schedule(reps, interval, ease, "good")
    assert longer > interval
    assert schedule(reps, longer, ease, "again")[:2] == (0, 1)
    assert schedule(5, 10, MIN_EASE, "again")[2] == MIN_EASE
    assert schedule(2, 3, 2.5, "easy")[1] > schedule(2, 3, 2.5, "good")[1] > schedule(2, 3, 2.5, "hard")[1]
    with pytest.raises(ValueError):
        schedule(0, 0, 2.5, "perfect")


def test_progress_and_review_queue(db):
    progress = Progress(db)
    passed = {"passed": True, "passed_count": 4, "total": 4}
    failed = {"passed": False, "passed_count": 1, "total": 4}

    progress.record_attempt("two-sum", failed, "bad")
    assert progress.review_queue() == {"due": [], "upcoming": []}
    progress.record_attempt("two-sum", passed, "good")
    assert progress.last_code("two-sum") == "good"
    assert progress.statuses()["two-sum"] == {
        "attempts": 2,
        "solved": True,
        "last_attempt": progress.statuses()["two-sum"]["last_attempt"],
    }

    queue = progress.review_queue()
    assert [item["id"] for item in queue["upcoming"]] == ["two-sum"]
    tomorrow = date.fromisoformat(queue["upcoming"][0]["due_date"])
    assert [item["id"] for item in progress.review_queue(tomorrow)["due"]] == ["two-sum"]

    stats = progress.stats()
    assert stats["solved"] == 1 and stats["attempts"] == 2
    assert stats["by_topic"][get_problem("two-sum").topic]["solved"] == 1


def test_viewing_the_solution_lowers_the_grade(db):
    progress = Progress(db)
    progress.mark_solution_viewed("two-sum")
    progress.record_attempt("two-sum", {"passed": True, "passed_count": 4, "total": 4}, "code")
    row = db.one("SELECT last_grade FROM reviews WHERE problem_id = 'two-sum'")
    assert row["last_grade"] == "hard"
