from __future__ import annotations
import sqlite3
from datetime import datetime, timezone
from typing import Any
from .config import database_path


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(database_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'note',
            created_at TEXT NOT NULL,
            pinned INTEGER NOT NULL DEFAULT 0
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event TEXT NOT NULL,
            level TEXT NOT NULL DEFAULT 'info',
            created_at TEXT NOT NULL
        )""")


def add_memory(content: str, category: str = "note") -> dict[str, Any]:
    timestamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO memories(content, category, created_at) VALUES (?, ?, ?)",
            (content.strip(), category.strip() or "note", timestamp),
        )
        row = conn.execute("SELECT * FROM memories WHERE id=?", (cur.lastrowid,)).fetchone()
    return dict(row)


def list_memories(query: str = "") -> list[dict[str, Any]]:
    with connect() as conn:
        if query.strip():
            rows = conn.execute(
                "SELECT * FROM memories WHERE content LIKE ? ORDER BY pinned DESC, id DESC LIMIT 100",
                (f"%{query.strip()}%",),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM memories ORDER BY pinned DESC, id DESC LIMIT 100"
            ).fetchall()
    return [dict(row) for row in rows]


def delete_memory(memory_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM memories WHERE id=?", (memory_id,))
        return cur.rowcount > 0


def log_event(event: str, level: str = "info") -> None:
    timestamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    with connect() as conn:
        conn.execute(
            "INSERT INTO activity(event, level, created_at) VALUES (?, ?, ?)",
            (event[:500], level[:20], timestamp),
        )


def list_activity() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM activity ORDER BY id DESC LIMIT 50").fetchall()
    return [dict(row) for row in rows]
