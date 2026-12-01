"""SQLite log of every question, answer and user feedback."""
import sqlite3

from app.config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS queries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    question TEXT, answer TEXT, found INTEGER, conflict INTEGER, mode TEXT
);
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    query_id INTEGER REFERENCES queries(id), helpful INTEGER, comment TEXT
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    return conn


def log_query(question: str, answer: str, found: bool, conflict: bool, mode: str) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO queries (question, answer, found, conflict, mode) VALUES (?, ?, ?, ?, ?)",
            (question, answer, found, conflict, mode),
        )
        return cur.lastrowid


def save_feedback(query_id: int, helpful: bool, comment: str) -> None:
    with connect() as conn:
        conn.execute("INSERT INTO feedback (query_id, helpful, comment) VALUES (?, ?, ?)", (query_id, helpful, comment))
