"""Attempt history and the spaced-repetition review queue.

Scheduling is a small SM-2 variant. A problem enters the queue the first time
it is solved and comes back after a growing interval:

* ``again`` (failed)            - back tomorrow, streak reset, ease lowered
* ``hard``  (needed the answer) - interval grows slowly, ease lowered a bit
* ``good``  (solved unaided)    - 1 day, 3 days, then interval * ease
* ``easy``                      - like good with a bonus, ease raised
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from ..db import Database
from .problems import PROBLEMS, get_problem

GRADES = ("again", "hard", "good", "easy")
MIN_EASE = 1.3
START_EASE = 2.5


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def schedule(repetitions: int, interval_days: int, ease: float, grade: str) -> tuple[int, int, float]:
    """Return the next (repetitions, interval_days, ease) for a review graded ``grade``."""
    if grade not in GRADES:
        raise ValueError(f"grade must be one of {GRADES}")
    if grade == "again":
        return 0, 1, max(MIN_EASE, ease - 0.2)
    if grade == "hard":
        ease = max(MIN_EASE, ease - 0.15)
        interval = 1 if repetitions == 0 else max(interval_days + 1, round(interval_days * 1.2))
        return repetitions + 1, interval, ease
    if grade == "easy":
        ease += 0.15
    if repetitions == 0:
        interval = 1
    elif repetitions == 1:
        interval = 3
    else:
        interval = max(interval_days + 1, round(interval_days * ease))
    if grade == "easy":
        interval = round(interval * 1.3) + 1
    return repetitions + 1, interval, ease


class Progress:
    def __init__(self, db: Database):
        self.db = db

    # ------------------------------------------------------------ attempts
    def record_attempt(self, problem_id: str, result: dict[str, Any], code: str) -> None:
        self.db.execute(
            "INSERT INTO attempts (problem_id, passed, passed_count, total, code, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                problem_id,
                int(result["passed"]),
                result["passed_count"],
                result["total"],
                code,
                now_iso(),
            ),
        )
        if result["passed"]:
            grade = "hard" if self.viewed_solution(problem_id) else "good"
            self.review(problem_id, grade)
        elif self.db.one("SELECT 1 FROM reviews WHERE problem_id = ?", (problem_id,)):
            self.review(problem_id, "again")

    def mark_solution_viewed(self, problem_id: str) -> None:
        self.db.execute(
            "INSERT OR IGNORE INTO solution_views (problem_id, viewed_at) VALUES (?, ?)",
            (problem_id, now_iso()),
        )

    def viewed_solution(self, problem_id: str) -> bool:
        return bool(self.db.one("SELECT 1 FROM solution_views WHERE problem_id = ?", (problem_id,)))

    def last_code(self, problem_id: str) -> str | None:
        row = self.db.one("SELECT code FROM attempts WHERE problem_id = ? ORDER BY id DESC LIMIT 1", (problem_id,))
        return row["code"] if row else None

    def statuses(self) -> dict[str, dict[str, Any]]:
        rows = self.db.query(
            "SELECT problem_id, COUNT(*) AS attempts, MAX(passed) AS solved, "
            "MAX(created_at) AS last_attempt FROM attempts GROUP BY problem_id"
        )
        return {
            row["problem_id"]: {
                "attempts": row["attempts"],
                "solved": bool(row["solved"]),
                "last_attempt": row["last_attempt"],
            }
            for row in rows
        }

    # -------------------------------------------------------------- review
    def review(self, problem_id: str, grade: str, today: date | None = None) -> dict[str, Any]:
        today = today or date.today()
        row = self.db.one("SELECT * FROM reviews WHERE problem_id = ?", (problem_id,))
        reps, interval, ease = (row["repetitions"], row["interval_days"], row["ease"]) if row else (0, 0, START_EASE)
        reps, interval, ease = schedule(reps, interval, ease, grade)
        due = (today + timedelta(days=interval)).isoformat()
        self.db.execute(
            "INSERT INTO reviews (problem_id, repetitions, interval_days, ease, due_date, "
            "last_grade, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(problem_id) DO UPDATE SET repetitions = excluded.repetitions, "
            "interval_days = excluded.interval_days, ease = excluded.ease, "
            "due_date = excluded.due_date, last_grade = excluded.last_grade, "
            "updated_at = excluded.updated_at",
            (problem_id, reps, interval, round(ease, 2), due, grade, now_iso()),
        )
        return {
            "problem_id": problem_id,
            "repetitions": reps,
            "interval_days": interval,
            "ease": round(ease, 2),
            "due_date": due,
        }

    def review_queue(self, today: date | None = None) -> dict[str, list[dict[str, Any]]]:
        today_iso = (today or date.today()).isoformat()
        due, upcoming = [], []
        for row in self.db.query("SELECT * FROM reviews ORDER BY due_date, problem_id"):
            problem = get_problem(row["problem_id"])
            if not problem:
                continue
            item = {**problem.summary(), **row}
            (due if row["due_date"] <= today_iso else upcoming).append(item)
        return {"due": due, "upcoming": upcoming}

    # --------------------------------------------------------------- stats
    def stats(self) -> dict[str, Any]:
        statuses = self.statuses()
        solved = {pid for pid, s in statuses.items() if s["solved"]}
        by_topic: dict[str, dict[str, int]] = {}
        by_difficulty: dict[str, dict[str, int]] = {}
        for problem in PROBLEMS:
            for bucket, key in ((by_topic, problem.topic), (by_difficulty, problem.difficulty)):
                entry = bucket.setdefault(key, {"solved": 0, "total": 0})
                entry["total"] += 1
                entry["solved"] += problem.id in solved
        return {
            "solved": len(solved),
            "attempted": len(statuses),
            "total": len(PROBLEMS),
            "attempts": sum(s["attempts"] for s in statuses.values()),
            "due_reviews": len(self.review_queue()["due"]),
            "by_topic": by_topic,
            "by_difficulty": by_difficulty,
        }
