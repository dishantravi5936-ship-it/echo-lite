"""Isolated SQLite persistence for ECHO preferences, reminders, facts, task history, and notes.

Standalone ``EchoMemory(db_path)`` keeps its full schema for isolated tests/tools.
Live runtime uses ``get_live_memory()`` backed by ``ultron_safety.DB_PATH`` (``ultron.db``)
with non-conflicting ``echo_*`` tables and SQLite FTS5 search so existing ``memory`` and
``reminders`` data is preserved with zero database duplication.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from ultron.core.paths import get_config_dir
from ultron.server.ultron_safety import looks_secret, redact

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
                (redact(command)[:300], int(ok), int(verified), redact(summary)[:500], time.time()),
            )
            return int(cur.lastrowid)

    def recent_tasks(self, limit: int = 10) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, command, ok, verified, summary, created_at FROM task_history ORDER BY created_at DESC LIMIT ?",
                (max(1, min(100, limit)),),
            ).fetchall()
            return [dict(r) for r in rows]


class LiveEchoMemory:
    """Unified live store reusing ``ultron_safety.DB_PATH`` without duplicating ``ultron.db``.

    Preserves existing ``actions``, ``memory``, ``reminders``, and ``kv`` tables verbatim.
    Adds non-conflicting ``echo_preferences``, ``echo_notes`` (+ FTS5), and ``echo_task_history``.
    """

    def __init__(self, db_path: Path | None = None) -> None:
        self._explicit_path = db_path
        self._fts_ready = False
        self._initialized_path: Path | None = None

    @property
    def db_path(self) -> Path:
        from ultron.server import ultron_safety
        return self._explicit_path or ultron_safety.DB_PATH

    def _connect(self) -> sqlite3.Connection:
        path = self.db_path
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        if self._initialized_path != path:
            self._ensure_schema(conn)
            self._initialized_path = path
        return conn

    def _ensure_schema(self, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS actions (ts REAL, channel TEXT, tool TEXT, args TEXT, result TEXT);
            CREATE TABLE IF NOT EXISTS memory (id INTEGER PRIMARY KEY, fact TEXT UNIQUE, ts REAL);
            CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY, due REAL, text TEXT, done INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
            CREATE TABLE IF NOT EXISTS echo_preferences (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS echo_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS echo_task_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                command TEXT NOT NULL,
                ok INTEGER NOT NULL,
                verified INTEGER NOT NULL,
                summary TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            """
        )
        try:
            conn.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS echo_notes_fts "
                "USING fts5(title, body, content='echo_notes', content_rowid='id')"
            )
            self._fts_ready = True
        except sqlite3.OperationalError:
            self._fts_ready = False

    def set_pref(self, key: str, value: Any) -> None:
        raw = json.dumps(value)
        if _is_sensitive(f"{key}={raw}"):
            raise ValueError("Refusing to store sensitive data in preferences.")
        with _LOCK, self._connect() as conn:
            conn.execute(
                "INSERT INTO echo_preferences(key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                (key.strip(), raw, time.time()),
            )

    def get_pref(self, key: str, default: Any = None) -> Any:
        with _LOCK, self._connect() as conn:
            row = conn.execute("SELECT value FROM echo_preferences WHERE key=?", (key.strip(),)).fetchone()
            return json.loads(row["value"]) if row else default

    def list_prefs(self) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute("SELECT key, value, updated_at FROM echo_preferences ORDER BY updated_at DESC").fetchall()
            return [{"key": r["key"], "value": json.loads(r["value"]), "updated_at": r["updated_at"]} for r in rows]

    def delete_pref(self, key: str) -> bool:
        with _LOCK, self._connect() as conn:
            cur = conn.execute("DELETE FROM echo_preferences WHERE key=?", (key.strip(),))
            return cur.rowcount > 0

    def add_note(self, title: str, body: str) -> int:
        if _is_sensitive(title) or _is_sensitive(body):
            raise ValueError("Refusing to store sensitive data in notes.")
        clean_title, clean_body = title.strip(), body.strip()
        with _LOCK, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO echo_notes(title, body, updated_at) VALUES (?, ?, ?)",
                (clean_title, clean_body, time.time()),
            )
            nid = int(cur.lastrowid)
            if self._fts_ready:
                conn.execute(
                    "INSERT INTO echo_notes_fts(rowid, title, body) VALUES (?, ?, ?)",
                    (nid, clean_title, clean_body),
                )
            return nid

    def search_notes(self, query: str) -> list[dict[str, Any]]:
        q = query.strip()
        if not q:
            return []
        with _LOCK, self._connect() as conn:
            if self._fts_ready:
                fts_q = " ".join(re.findall(r"[A-Za-z0-9_]+", q))
                if fts_q:
                    try:
                        rows = conn.execute(
                            "SELECT n.id, n.title, n.body, n.updated_at "
                            "FROM echo_notes_fts f JOIN echo_notes n ON n.id = f.rowid "
                            "WHERE echo_notes_fts MATCH ? ORDER BY bm25(echo_notes_fts) LIMIT 20",
                            (fts_q,),
                        ).fetchall()
                        return [dict(r) for r in rows]
                    except sqlite3.OperationalError:
                        pass
            like = f"%{q}%"
            rows = conn.execute(
                "SELECT id, title, body, updated_at FROM echo_notes WHERE title LIKE ? OR body LIKE ? ORDER BY updated_at DESC LIMIT 20",
                (like, like),
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_note(self, note_id: int) -> bool:
        nid = int(note_id)
        with _LOCK, self._connect() as conn:
            row = conn.execute("SELECT title, body FROM echo_notes WHERE id=?", (nid,)).fetchone()
            if not row:
                return False
            if self._fts_ready:
                try:
                    conn.execute(
                        "INSERT INTO echo_notes_fts(echo_notes_fts, rowid, title, body) VALUES('delete', ?, ?, ?)",
                        (nid, row["title"], row["body"]),
                    )
                except sqlite3.OperationalError:
                    pass
            cur = conn.execute("DELETE FROM echo_notes WHERE id=?", (nid,))
            return cur.rowcount > 0

    def delete_fact(self, fact_id: int) -> bool:
        with _LOCK, self._connect() as conn:
            cur = conn.execute("DELETE FROM memory WHERE id=?", (int(fact_id),))
            return cur.rowcount > 0

    def log_task(self, command: str, ok: bool, verified: bool, summary: str) -> int:
        with _LOCK, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO echo_task_history(command, ok, verified, summary, created_at) VALUES (?, ?, ?, ?, ?)",
                (redact(command)[:300], int(ok), int(verified), redact(summary)[:500], time.time()),
            )
            conn.execute(
                "DELETE FROM echo_task_history WHERE id <= (SELECT MAX(id) - 500 FROM echo_task_history)"
            )
            return int(cur.lastrowid)

    def recent_tasks(self, limit: int = 10) -> list[dict[str, Any]]:
        with _LOCK, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, command, ok, verified, summary, created_at FROM echo_task_history ORDER BY created_at DESC LIMIT ?",
                (max(1, min(100, limit)),),
            ).fetchall()
            return [dict(r) for r in rows]

    def inspect_all(self, limit: int = 50) -> dict[str, Any]:
        """Return safe, redacted view of existing memory, reminders, preferences, notes, and tasks."""
        cap = max(1, min(200, limit))
        with _LOCK, self._connect() as conn:
            facts = [
                {"id": r["id"], "fact": redact(str(r["fact"])), "ts": r["ts"]}
                for r in conn.execute("SELECT id, fact, ts FROM memory ORDER BY id DESC LIMIT ?", (cap,)).fetchall()
            ]
            reminders = [
                {"id": r["id"], "due": r["due"], "text": redact(str(r["text"])), "done": bool(r["done"])}
                for r in conn.execute("SELECT id, due, text, done FROM reminders WHERE done=0 ORDER BY due ASC LIMIT ?", (cap,)).fetchall()
            ]
            prefs = [
                {"key": r["key"], "value": json.loads(r["value"]), "updated_at": r["updated_at"]}
                for r in conn.execute("SELECT key, value, updated_at FROM echo_preferences ORDER BY updated_at DESC LIMIT ?", (cap,)).fetchall()
            ]
            notes = [
                {"id": r["id"], "title": redact(str(r["title"])), "body": redact(str(r["body"])), "updated_at": r["updated_at"]}
                for r in conn.execute("SELECT id, title, body, updated_at FROM echo_notes ORDER BY updated_at DESC LIMIT ?", (cap,)).fetchall()
            ]
            tasks = [
                dict(r)
                for r in conn.execute("SELECT id, command, ok, verified, summary, created_at FROM echo_task_history ORDER BY created_at DESC LIMIT ?", (min(cap, 50),)).fetchall()
            ]
        return {
            "db_path": str(self.db_path),
            "fts5_enabled": self._fts_ready,
            "facts": facts,
            "reminders": reminders,
            "preferences": prefs,
            "notes": notes,
            "recent_tasks": tasks,
        }


_LIVE_MEMORY = LiveEchoMemory()


def get_live_memory() -> LiveEchoMemory:
    return _LIVE_MEMORY
