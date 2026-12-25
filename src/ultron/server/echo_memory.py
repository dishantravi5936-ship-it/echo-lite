"""Isolated SQLite persistence for ECHO preferences, reminders, facts, task history, and notes."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from ultron.core.paths import get_config_dir
from ultron.server.ultron_safety import looks_secret

_SECRET_RE = re.compile(
    r"(?:AIza[0-9A-Za-z_-]{16,}|sk-[0-9A-Za-z_-]{16,}|(?:api[_-]?key|password|secret|token)\s*[:=]\s*\S+)",
    re.I,
)


def _is_sensitive(text: str) -> bool:
    return bool(looks_secret(text) or _SECRET_RE.search(text))

_DB_PATH = get_config_dir() / "echo-memory.db"
_LOCK = threading.Lock()


class EchoMemory:
    """Local SQLite store with secret blocking and zero external vector DB dependency."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or _DB_PATH
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with _LOCK, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS preferences (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    due_at REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS task_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    command TEXT NOT NULL,
                    ok INTEGER NOT NULL,
                    verified INTEGER NOT NULL,
                    summary TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                """
            )

    def set_pref(self, key: str, value: Any) -> None:
        raw = json.dumps(value)
        if _is_sensitive(f"{key}={raw}"):
            raise ValueError("Refusing to store sensitive data in preferences.")
        with _LOCK, self._connect() as conn:
            conn.execute(
                "INSERT INTO preferences(key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                (key, raw, time.time()),
            )

    def get_pref(self, key: str, default: Any = None) -> Any:
        with _LOCK, self._connect() as conn:
            row = conn.execute("SELECT value FROM preferences WHERE key=?", (key,)).fetchone()
            return json.loads(row["value"]) if row else default

    def delete_pref(self, key: str) -> bool:
        with _LOCK, self._connect() as conn:
            cur = conn.execute("DELETE FROM preferences WHERE key=?", (key,))
            return cur.rowcount > 0

    def add_reminder(self, text: str, in_minutes: int) -> dict[str, Any]:
        if _is_sensitive(text):
            raise ValueError("Refusing to store sensitive data in reminders.")
        now = time.time()
        due = now + max(1, int(in_minutes)) * 60
        with _LOCK, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO reminders(text, due_at, status, created_at) VALUES (?, ?, 'pending', ?)",
                (text.strip(), due, now),
            )
            rid = int(cur.lastrowid)
        return {"id": rid, "text": text.strip(), "due_at": due, "status": "pending"}

    def list_reminders(self, *, include_completed: bool = False) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            if include_completed:
                rows = conn.execute("SELECT id, text, due_at, status, created_at FROM reminders ORDER BY due_at ASC").fetchall()
            else:
                rows = conn.execute("SELECT id, text, due_at, status, created_at FROM reminders WHERE status='pending' ORDER BY due_at ASC").fetchall()
            return [dict(r) for r in rows]

    def complete_reminder(self, reminder_id: int) -> bool:
        with _LOCK, self._connect() as conn:
            cur = conn.execute("UPDATE reminders SET status='done' WHERE id=?", (int(reminder_id),))
            return cur.rowcount > 0

    def delete_reminder(self, reminder_id: int) -> bool:
        with _LOCK, self._connect() as conn:
            cur = conn.execute("DELETE FROM reminders WHERE id=?", (int(reminder_id),))
            return cur.rowcount > 0

    def save_fact(self, text: str) -> int:
        if _is_sensitive(text):
            raise ValueError("Refusing to store sensitive data in facts.")
        with _LOCK, self._connect() as conn:
            cur = conn.execute("INSERT INTO facts(text, created_at) VALUES (?, ?)", (text.strip(), time.time()))
            return int(cur.lastrowid)

    def search_facts(self, query: str) -> list[dict[str, Any]]:
        like = f"%{query.strip()}%"
        with _LOCK, self._connect() as conn:
            rows = conn.execute("SELECT id, text, created_at FROM facts WHERE text LIKE ? ORDER BY created_at DESC LIMIT 20", (like,)).fetchall()
            return [dict(r) for r in rows]

    def delete_fact(self, fact_id: int) -> bool:
        with _LOCK, self._connect() as conn:
            cur = conn.execute("DELETE FROM facts WHERE id=?", (int(fact_id),))
            return cur.rowcount > 0

    def add_note(self, title: str, body: str) -> int:
        if _is_sensitive(title) or _is_sensitive(body):
            raise ValueError("Refusing to store sensitive data in notes.")
        with _LOCK, self._connect() as conn:
            cur = conn.execute("INSERT INTO notes(title, body, updated_at) VALUES (?, ?, ?)", (title.strip(), body.strip(), time.time()))
            return int(cur.lastrowid)

    def search_notes(self, query: str) -> list[dict[str, Any]]:
        like = f"%{query.strip()}%"
        with _LOCK, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, title, body, updated_at FROM notes WHERE title LIKE ? OR body LIKE ? ORDER BY updated_at DESC LIMIT 20",
                (like, like),
            ).fetchall()
            return [dict(r) for r in rows]

    def log_task(self, command: str, ok: bool, verified: bool, summary: str) -> int:
        with _LOCK, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO task_history(command, ok, verified, summary, created_at) VALUES (?, ?, ?, ?, ?)",
                (command[:300], int(ok), int(verified), summary[:500], time.time()),
            )
            return int(cur.lastrowid)

    def recent_tasks(self, limit: int = 10) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, command, ok, verified, summary, created_at FROM task_history ORDER BY created_at DESC LIMIT ?",
                (max(1, min(100, limit)),),
            ).fetchall()
            return [dict(r) for r in rows]
