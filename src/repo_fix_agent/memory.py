from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


class MemoryStore:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS fix_feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    repository TEXT NOT NULL,
                    issue_number INTEGER NOT NULL,
                    issue_title TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    notes TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def record(self, repository: str, issue_number: int, issue_title: str, outcome: str, notes: str) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "INSERT INTO fix_feedback (repository, issue_number, issue_title, outcome, notes) VALUES (?, ?, ?, ?, ?)",
                (repository, issue_number, issue_title, outcome, notes),
            )

    def similar(self, repository: str, keywords: list[str], limit: int = 10) -> list[dict[str, Any]]:
        if not keywords:
            where = "repository = ?"
            parameters: tuple[Any, ...] = (repository,)
        else:
            escaped_keywords = [
                keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                for keyword in keywords
            ]
            clauses = " OR ".join("issue_title LIKE ? ESCAPE '\\'" for _ in escaped_keywords)
            where = f"repository = ? AND ({clauses})"
            parameters = (repository, *(f"%{keyword}%" for keyword in escaped_keywords))
        with sqlite3.connect(self.path) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                f"SELECT issue_number, issue_title, outcome, notes, created_at "
                f"FROM fix_feedback WHERE {where} ORDER BY id DESC LIMIT ?",
                (*parameters, limit),
            ).fetchall()
        return [dict(row) for row in rows]

