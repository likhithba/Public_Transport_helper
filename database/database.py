"""SQLite persistence layer (owner: Member 3 - Nishtala Mythili).

Tables
------
sessions         one row per conversation session
messages         full user/assistant turn history
journey_state    current trip context (slots as JSON) per session  -> L5 working memory
journey_history  snapshot of every journey for which results were shown -> L5 episodic memory
tool_calls       audit log of every tool invocation                 -> L4 evidence
llm_calls        audit log of every NVIDIA LLM call (model, latency, fallback) -> LLM evidence

Every statement uses ``CREATE ... IF NOT EXISTS`` and the whole schema is replayed by
``get_connection``, so a database file created before a table was added keeps its rows and
simply gains the new table on the next open.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "conversation_memory.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id   TEXT PRIMARY KEY,
    created_at   TEXT NOT NULL,
    last_active  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL REFERENCES sessions(session_id),
    turn        INTEGER NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('user','assistant')),
    text        TEXT NOT NULL,
    intent      TEXT,
    ts          TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS journey_state (
    session_id  TEXT PRIMARY KEY REFERENCES sessions(session_id),
    slots_json  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS journey_history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id    TEXT NOT NULL REFERENCES sessions(session_id),
    journey_json  TEXT NOT NULL,
    status        TEXT NOT NULL,
    ts            TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tool_calls (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   TEXT NOT NULL,
    turn         INTEGER NOT NULL,
    tool_name    TEXT NOT NULL,
    args_json    TEXT NOT NULL,
    status       TEXT NOT NULL,
    result_json  TEXT,
    latency_ms   REAL NOT NULL,
    ts           TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS llm_calls (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id    TEXT NOT NULL,
    turn          INTEGER NOT NULL,
    model         TEXT NOT NULL,
    ok            INTEGER NOT NULL,
    latency_ms    REAL NOT NULL,
    used_fallback INTEGER NOT NULL,
    error         TEXT,
    ts            TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, turn);
CREATE INDEX IF NOT EXISTS idx_tool_calls_session ON tool_calls(session_id, turn);
CREATE INDEX IF NOT EXISTS idx_llm_calls_session ON llm_calls(session_id, turn);
"""


#: every table that holds per-session data, in a safe delete order (children before parents)
SESSION_TABLES = ("messages", "journey_state", "journey_history", "tool_calls", "llm_calls")


def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    conn.commit()
    return conn
