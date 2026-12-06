"""Persistent conversation memory (L5) (owner: Member 3 - Nishtala Mythili).

Two kinds of memory are kept in SQLite:
* working memory  - the current journey slots (source, destination, time,
                    time type, mode, optimisation, last results summary)
* episodic memory - every journey the user was shown results for, plus the
                    full message history.
Because both live in SQLite (not in Python variables) the context survives
an application restart: re-open the same session id and the trip continues.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from database.database import DEFAULT_DB_PATH, get_connection

EMPTY_SLOTS: dict[str, Any] = {
    "source": None,          # stop_id
    "destination": None,     # stop_id
    "time_min": None,        # minutes since midnight
    "time_type": "depart",   # 'depart' | 'arrive'
    "time_is_now": False,
    "mode": "any",           # 'bus' | 'metro' | 'any'
    "optimise": "fastest",   # 'fastest' | 'cheapest' | 'fewest_transfers'
    "awaiting": None,        # slot the assistant last asked for
    "last_results": [],      # compact summary of itineraries last shown
}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class MemoryManager:
    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH):
        self.conn = get_connection(db_path)

    # ------------------------------------------------------------ sessions
    def create_session(self, session_id: Optional[str] = None) -> str:
        sid = session_id or uuid.uuid4().hex[:12]
        ts = _now()
        self.conn.execute(
            "INSERT OR IGNORE INTO sessions(session_id, created_at, last_active) VALUES (?,?,?)",
            (sid, ts, ts))
        self.conn.execute(
            "INSERT OR IGNORE INTO journey_state(session_id, slots_json, updated_at) VALUES (?,?,?)",
            (sid, json.dumps(EMPTY_SLOTS), ts))
        self.conn.commit()
        return sid

    def session_exists(self, session_id: str) -> bool:
        return self.conn.execute("SELECT 1 FROM sessions WHERE session_id=?",
                                 (session_id,)).fetchone() is not None

    def touch(self, session_id: str) -> None:
        self.conn.execute("UPDATE sessions SET last_active=? WHERE session_id=?",
                          (_now(), session_id))
        self.conn.commit()

    # ------------------------------------------------------------ messages
    def next_turn(self, session_id: str) -> int:
        row = self.conn.execute("SELECT COALESCE(MAX(turn),0) AS t FROM messages WHERE session_id=?",
                                (session_id,)).fetchone()
        return int(row["t"]) + 1

    def add_message(self, session_id: str, turn: int, role: str, text: str,
                    intent: Optional[str] = None) -> None:
        self.conn.execute(
            "INSERT INTO messages(session_id, turn, role, text, intent, ts) VALUES (?,?,?,?,?,?)",
            (session_id, turn, role, text, intent, _now()))
        self.conn.commit()

    def get_history(self, session_id: str, limit: int = 50) -> list[dict]:
        rows = self.conn.execute(
            "SELECT turn, role, text, intent, ts FROM messages WHERE session_id=? "
            "ORDER BY id DESC LIMIT ?", (session_id, limit)).fetchall()
        return [dict(r) for r in reversed(rows)]

    # ------------------------------------------------------------ working memory
    def get_state(self, session_id: str) -> dict:
        row = self.conn.execute("SELECT slots_json FROM journey_state WHERE session_id=?",
                                (session_id,)).fetchone()
        if row is None:
            self.create_session(session_id)
            return dict(EMPTY_SLOTS)
        state = dict(EMPTY_SLOTS)
        state.update(json.loads(row["slots_json"]))
        return state

    def save_state(self, session_id: str, state: dict) -> None:
        self.conn.execute(
            "UPDATE journey_state SET slots_json=?, updated_at=? WHERE session_id=?",
            (json.dumps(state), _now(), session_id))
        self.conn.commit()

    def update_slots(self, session_id: str, **changes) -> dict:
        state = self.get_state(session_id)
        state.update(changes)
        self.save_state(session_id, state)
        return state

    def reset_state(self, session_id: str) -> dict:
        """Archive the current journey (if any) and clear working memory."""
        state = self.get_state(session_id)
        if state.get("source") or state.get("destination"):
            self.add_journey(session_id, state, status="closed")
        fresh = dict(EMPTY_SLOTS)
        self.save_state(session_id, fresh)
        return fresh

    # ------------------------------------------------------------ episodic memory
    def add_journey(self, session_id: str, state: dict, status: str = "shown") -> None:
        snap = {k: state.get(k) for k in
                ("source", "destination", "time_min", "time_type", "mode", "optimise", "last_results")}
        last = self.get_journeys(session_id, limit=1)
        if last and status == "shown" and {k: v for k, v in last[0]["journey"].items()} == snap:
            return  # identical consecutive snapshot - avoid duplicates
        self.conn.execute(
            "INSERT INTO journey_history(session_id, journey_json, status, ts) VALUES (?,?,?,?)",
            (session_id, json.dumps(snap), status, _now()))
        self.conn.commit()

    def get_journeys(self, session_id: str, limit: int = 10) -> list[dict]:
        rows = self.conn.execute(
            "SELECT journey_json, status, ts FROM journey_history WHERE session_id=? "
            "ORDER BY id DESC LIMIT ?", (session_id, limit)).fetchall()
        return [{"journey": json.loads(r["journey_json"]), "status": r["status"], "ts": r["ts"]}
                for r in rows]

    # ------------------------------------------------------------ tool audit log
    def log_tool_call(self, session_id: str, turn: int, tool_name: str, args: dict,
                      status: str, result: Any, latency_ms: float) -> None:
        self.conn.execute(
            "INSERT INTO tool_calls(session_id, turn, tool_name, args_json, status, result_json, "
            "latency_ms, ts) VALUES (?,?,?,?,?,?,?,?)",
            (session_id, turn, tool_name, json.dumps(args, default=str), status,
             json.dumps(result, default=str)[:4000], round(latency_ms, 2), _now()))
        self.conn.commit()

    def get_tool_calls(self, session_id: str, turn: Optional[int] = None) -> list[dict]:
        if turn is None:
            rows = self.conn.execute("SELECT * FROM tool_calls WHERE session_id=? ORDER BY id",
                                     (session_id,)).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM tool_calls WHERE session_id=? AND turn=? ORDER BY id",
                (session_id, turn)).fetchall()
        return [dict(r) for r in rows]

    def close(self) -> None:
        self.conn.close()
