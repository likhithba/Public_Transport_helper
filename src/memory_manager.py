"""Persistent conversation memory (L5) (owner: Member 3 - Nishtala Mythili).

Two kinds of memory are kept in SQLite:
* working memory  - the current journey slots (source, destination, time,
                    time type, mode, optimisation, last results summary)
* episodic memory - every journey the user was shown results for, plus the
                    full message history.
Because both live in SQLite (not in Python variables) the context survives
an application restart: re-open the same session id and the trip continues.

On top of those two stores this module also provides
* session management  - list / summarise / export / purge sessions
                        (used by ``scripts/inspect_memory.py``)
* the LLM bridge      - ``build_llm_context`` turns the stored frame plus the last few
                        turns into the context dict documented in ``src/llm_types.py``,
                        and ``log_llm_call`` audits every NVIDIA LLM call.
"""
from __future__ import annotations

import json
import statistics
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from database.database import DEFAULT_DB_PATH, SESSION_TABLES, get_connection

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


def format_minutes(time_min: Optional[int]) -> Optional[str]:
    """Minutes since midnight -> a clock the model can read ("9:00 AM"); None stays None."""
    if time_min is None:
        return None
    hours, minutes = divmod(int(time_min) % (24 * 60), 60)
    suffix = "AM" if hours < 12 else "PM"
    return f"{hours % 12 or 12}:{minutes:02d} {suffix}"


class MemoryManager:
    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH,
                 stop_names: Optional[dict[str, str]] = None):
        """``stop_names`` maps stop_id -> stop name (``TransportData.stop_names``).

        It is injected rather than read from the CSVs here, so the memory layer never
        depends on the transport data layer. Without it ``build_llm_context`` falls back
        to reporting raw stop ids.
        """
        self.db_path = Path(db_path)
        self.conn = get_connection(db_path)
        self.stop_names = dict(stop_names or {})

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

    # ------------------------------------------------------------ LLM call log
    def log_llm_call(self, session_id: str, turn: int, model: str, ok: bool,
                     latency_ms: float, used_fallback: bool = False,
                     error: Optional[str] = None) -> None:
        """Audit one NVIDIA LLM call.

        Deliberately stores no API key and no prompt text - only the model name, the
        outcome, how long it took, whether the rule-based fallback had to be used and a
        short error label. That keeps the log safe to commit as evidence.
        """
        self.conn.execute(
            "INSERT INTO llm_calls(session_id, turn, model, ok, latency_ms, used_fallback, "
            "error, ts) VALUES (?,?,?,?,?,?,?,?)",
            (session_id, turn, model, int(bool(ok)), round(float(latency_ms), 2),
             int(bool(used_fallback)), (str(error)[:200] if error else None), _now()))
        self.conn.commit()

    def get_llm_calls(self, session_id: str) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM llm_calls WHERE session_id=? ORDER BY id",
                                 (session_id,)).fetchall()
        return [dict(r) for r in rows]

    def llm_stats(self, session_id: str) -> dict:
        """Call count, fallback count and median latency of the successful calls."""
        rows = self.conn.execute(
            "SELECT ok, latency_ms, used_fallback FROM llm_calls WHERE session_id=?",
            (session_id,)).fetchall()
        done = [r["latency_ms"] for r in rows if r["ok"]]
        return {
            "llm_calls": len(rows),
            "llm_failures": sum(1 for r in rows if not r["ok"]),
            "llm_fallbacks": sum(1 for r in rows if r["used_fallback"]),
            "llm_latency_median_ms": round(statistics.median(done), 2) if done else None,
        }

    # ------------------------------------------------------------ LLM context
    def stop_name(self, stop_id: Optional[str]) -> Optional[str]:
        """Stop name for the model to read; the raw id if the mapping was not injected."""
        if not stop_id:
            return None
        return self.stop_names.get(stop_id, stop_id)

    def build_llm_context(self, session_id: str, max_turns: int = 4,
                          stop_names: Optional[dict[str, str]] = None) -> dict:
        """Stored frame + the last ``max_turns`` turns, in the `src/llm_types.py` shape.

        Stop **names** (not ids) and a readable clock are used because the model reads
        this text. ``stop_names`` overrides the mapping given to the constructor.

        An unknown session yields an empty frame and no turns: `source`, `destination`,
        `time` and `awaiting` are None, while `time_type`, `mode` and `optimise` keep the
        defaults the contract in `src/llm_types.py` requires them to always carry.
        """
        if stop_names is not None:
            names = dict(stop_names)
        else:
            names = self.stop_names
        state = (dict(EMPTY_SLOTS) if not self.session_exists(session_id)
                 else self.get_state(session_id))
        rows = self.conn.execute(
            "SELECT role, text FROM messages WHERE session_id=? ORDER BY id DESC LIMIT ?",
            (session_id, max(0, int(max_turns)))).fetchall()
        return {
            "state": {
                "source": names.get(state["source"], state["source"]) if state["source"] else None,
                "destination": (names.get(state["destination"], state["destination"])
                                if state["destination"] else None),
                "time": format_minutes(state.get("time_min")),
                "time_type": state.get("time_type") or "depart",
                "mode": state.get("mode") or "any",
                "optimise": state.get("optimise") or "fastest",
                "awaiting": state.get("awaiting"),
            },
            # oldest first, so the newest reply is the last thing the model reads
            "recent_turns": [{"role": r["role"], "text": r["text"][:300]}
                             for r in reversed(rows)],
        }

    # ------------------------------------------------------------ session management
    def list_sessions(self, limit: int = 50) -> list[dict]:
        """All sessions, most recently active first."""
        rows = self.conn.execute(
            "SELECT s.session_id, s.created_at, s.last_active,"
            " (SELECT COALESCE(MAX(turn),0) FROM messages m WHERE m.session_id=s.session_id)"
            "   AS turns,"
            " (SELECT COUNT(*) FROM journey_history j WHERE j.session_id=s.session_id)"
            "   AS journeys,"
            " (SELECT COUNT(*) FROM tool_calls t WHERE t.session_id=s.session_id)"
            "   AS tool_calls,"
            " (SELECT COUNT(*) FROM llm_calls l WHERE l.session_id=s.session_id)"
            "   AS llm_calls"
            " FROM sessions s ORDER BY s.last_active DESC, s.session_id LIMIT ?",
            (limit,)).fetchall()
        return [dict(r) for r in rows]

    def session_summary(self, session_id: str) -> Optional[dict]:
        """Counts plus the current frame for one session, or None if it does not exist.

        Unlike `get_state` this never creates the session: inspecting memory must not
        change it. Counting is done in SQL rather than by loading rows into Python.
        """
        row = self.conn.execute(
            "SELECT session_id, created_at, last_active FROM sessions WHERE session_id=?",
            (session_id,)).fetchone()
        if row is None:
            return None
        counts = self.conn.execute(
            "SELECT (SELECT COALESCE(MAX(turn),0) FROM messages WHERE session_id=?) AS turns,"
            " (SELECT COUNT(*) FROM messages WHERE session_id=?) AS messages,"
            " (SELECT COUNT(*) FROM journey_history WHERE session_id=?) AS journeys,"
            " (SELECT COUNT(*) FROM tool_calls WHERE session_id=?) AS tool_calls,"
            " (SELECT COUNT(*) FROM tool_calls WHERE session_id=? AND status<>'ok')"
            "   AS tool_errors",
            (session_id,) * 5).fetchone()
        summary = {
            "session_id": row["session_id"],
            "created_at": row["created_at"],
            "last_active": row["last_active"],
            **{k: int(counts[k]) for k in counts.keys()},
        }
        summary.update(self.llm_stats(session_id))
        summary["current_state"] = self.get_state(session_id)
        return summary

    def export_session(self, session_id: str) -> Optional[dict]:
        """Every stored row for one session as plain JSON-serialisable dicts."""
        row = self.conn.execute("SELECT * FROM sessions WHERE session_id=?",
                                (session_id,)).fetchone()
        if row is None:
            return None

        def rows(sql: str) -> list[dict]:
            return [dict(r) for r in self.conn.execute(sql, (session_id,)).fetchall()]

        state = self.conn.execute("SELECT slots_json, updated_at FROM journey_state "
                                  "WHERE session_id=?", (session_id,)).fetchone()
        return {
            "exported_at": _now(),
            "session": dict(row),
            "journey_state": {"slots": json.loads(state["slots_json"]),
                              "updated_at": state["updated_at"]} if state else None,
            "messages": rows("SELECT turn, role, text, intent, ts FROM messages "
                             "WHERE session_id=? ORDER BY id"),
            "journey_history": [
                {"journey": json.loads(r["journey_json"]), "status": r["status"], "ts": r["ts"]}
                for r in self.conn.execute("SELECT journey_json, status, ts FROM journey_history "
                                           "WHERE session_id=? ORDER BY id",
                                           (session_id,)).fetchall()],
            "tool_calls": rows("SELECT turn, tool_name, args_json, status, result_json, "
                               "latency_ms, ts FROM tool_calls WHERE session_id=? ORDER BY id"),
            "llm_calls": rows("SELECT turn, model, ok, latency_ms, used_fallback, error, ts "
                              "FROM llm_calls WHERE session_id=? ORDER BY id"),
        }

    def sessions_older_than(self, older_than_days: float) -> list[str]:
        """Session ids whose last activity is older than the cutoff (drives the dry run)."""
        cutoff = (datetime.now() - timedelta(days=float(older_than_days))).isoformat(
            timespec="seconds")
        return [r["session_id"] for r in self.conn.execute(
            "SELECT session_id FROM sessions WHERE last_active < ? ORDER BY last_active",
            (cutoff,)).fetchall()]

    def purge_sessions(self, older_than_days: float) -> int:
        """Delete every trace of sessions inactive for longer than the cutoff.

        All six tables are cleared in one transaction, so an interrupted purge can never
        leave messages or tool calls orphaned from their session. Returns the number of
        sessions removed.
        """
        stale = self.sessions_older_than(older_than_days)
        if not stale:
            return 0
        marks = ",".join("?" * len(stale))
        with self.conn:                      # one transaction: commit or rollback together
            for table in SESSION_TABLES:     # children before sessions (foreign keys are ON)
                self.conn.execute(f"DELETE FROM {table} WHERE session_id IN ({marks})", stale)
            self.conn.execute(f"DELETE FROM sessions WHERE session_id IN ({marks})", stale)
        return len(stale)

    def close(self) -> None:
        self.conn.close()
