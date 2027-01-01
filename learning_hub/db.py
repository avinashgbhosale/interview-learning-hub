"""SQLite storage for progress, review schedule, quiz results and experiments."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id TEXT NOT NULL,
    passed INTEGER NOT NULL,
    passed_count INTEGER NOT NULL,
    total INTEGER NOT NULL,
    code TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS attempts_problem ON attempts(problem_id);
CREATE TABLE IF NOT EXISTS reviews (
    problem_id TEXT PRIMARY KEY,
    repetitions INTEGER NOT NULL,
    interval_days INTEGER NOT NULL,
    ease REAL NOT NULL,
    due_date TEXT NOT NULL,
    last_grade TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS solution_views (
    problem_id TEXT PRIMARY KEY,
    viewed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS study_progress (
    item_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    completed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    subject TEXT NOT NULL,
    score REAL NOT NULL,
    total REAL NOT NULL,
    detail TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS experiments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    config TEXT NOT NULL,
    metrics TEXT NOT NULL,
    rows TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def data_dir() -> Path:
    path = Path(os.environ.get("LEARNING_HUB_DATA", "var"))
    path.mkdir(parents=True, exist_ok=True)
    return path


class Database:
    """Thin wrapper around one SQLite file; safe to share between threads."""

    def __init__(self, path: str | Path | None = None):
        self.path = str(path) if path else str(data_dir() / "hub.db")
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    @contextmanager
    def _cursor(self) -> Iterator[sqlite3.Cursor]:
        with self._lock:
            cursor = self._conn.cursor()
            try:
                yield cursor
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise
            finally:
                cursor.close()

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> int:
        with self._cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.lastrowid or 0

    def query(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._cursor() as cursor:
            cursor.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]

    def one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def close(self) -> None:
        with self._lock:
            self._conn.close()


def dumps(value: Any) -> str:
    return json.dumps(value, sort_keys=True)
