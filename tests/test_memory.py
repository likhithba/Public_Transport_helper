"""Persistent memory tests (Member 3)."""
import json
import sqlite3
from datetime import datetime, timedelta

import pytest

from src.conversation_manager import ConversationManager
from src.memory_manager import EMPTY_SLOTS, MemoryManager


def test_session_and_state_roundtrip(tmp_path):
    mm = MemoryManager(tmp_path / "m.db")
    sid = mm.create_session("s1")
    assert mm.get_state(sid) == EMPTY_SLOTS
    mm.update_slots(sid, source="MAJ", time_min=540)
    assert mm.get_state(sid)["source"] == "MAJ"


def test_state_survives_restart(tmp_path):
    db = tmp_path / "persist.db"
    cm1 = ConversationManager(db)
    cm1.handle("p1", "Majestic to Whitefield at 9 am")
    cm1.memory.close()
    cm2 = ConversationManager(db)               # simulated application restart
    st = cm2.memory.get_state("p1")
    assert st["source"] == "MAJ" and st["destination"] == "WHF" and st["time_min"] == 540
    r = cm2.handle("p1", "what was my last journey?")
    assert "Whitefield" in r.text


def test_history_and_reset(tmp_path):
    mm = MemoryManager(tmp_path / "h.db")
    sid = mm.create_session()
    mm.add_message(sid, 1, "user", "hi")
    mm.add_message(sid, 1, "assistant", "hello")
    assert [m["role"] for m in mm.get_history(sid)] == ["user", "assistant"]
    mm.update_slots(sid, source="MAJ", destination="ECY")
    fresh = mm.reset_state(sid)
    assert fresh["source"] is None
    assert mm.get_journeys(sid)[0]["status"] == "closed"


def test_tool_calls_logged(cm):
    cm.handle("t1", "Majestic to Electronic City at 8:30 am")
    names = [c["tool_name"] for c in cm.memory.get_tool_calls("t1")]
    assert {"find_routes", "find_trips", "compare_routes"} <= set(names)


def test_sessions_isolated(cm):
    cm.handle("a", "Majestic to Whitefield at 9 am")
    assert cm.memory.get_state("b")["source"] is None


# --------------------------------------------------------------- session management
def _planned_session(tmp_path):
    """One session that has really planned a journey, for the summary/export tests."""
    cm = ConversationManager(db_path=tmp_path / "s.db")
    cm.handle("plan1", "Majestic to Electronic City at 8:30 am")
    return cm


def test_list_sessions_orders_by_last_activity(tmp_path):
    mm = MemoryManager(tmp_path / "l.db")
    for sid in ("old", "middle", "recent"):
        mm.create_session(sid)
    # last_active has second resolution, so set it explicitly instead of sleeping
    for sid, when in (("old", "2026-01-01T00:00:00"),
                      ("middle", "2026-06-01T00:00:00"),
                      ("recent", "2026-12-01T00:00:00")):
        mm.conn.execute("UPDATE sessions SET last_active=? WHERE session_id=?", (when, sid))
    mm.conn.commit()
    assert [s["session_id"] for s in mm.list_sessions()] == ["recent", "middle", "old"]


def test_session_summary_after_planned_journey(tmp_path):
    cm = _planned_session(tmp_path)
    summary = cm.memory.session_summary("plan1")
    assert summary["turns"] >= 1
    assert summary["journeys"] >= 1
    assert summary["tool_calls"] >= 3 and summary["tool_errors"] == 0
    assert summary["current_state"]["source"] == "MAJ"
    assert summary["current_state"]["destination"] == "ECY"


def test_session_summary_unknown_session_creates_nothing(tmp_path):
    mm = MemoryManager(tmp_path / "u.db")
    assert mm.session_summary("does-not-exist") is None
    # get_state auto-creates a session; inspecting must not
    assert mm.conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
    assert mm.conn.execute("SELECT COUNT(*) FROM journey_state").fetchone()[0] == 0


def test_session_summary_counts_tool_errors(tmp_path):
    mm = MemoryManager(tmp_path / "e.db")
    sid = mm.create_session("err")
    mm.log_tool_call(sid, 1, "find_routes", {}, "ok", {}, 1.0)
    mm.log_tool_call(sid, 1, "find_trips", {}, "error", None, 1.0)
    summary = mm.session_summary(sid)
    assert summary["tool_calls"] == 2 and summary["tool_errors"] == 1


def test_export_session_round_trip(tmp_path):
    cm = _planned_session(tmp_path)
    data = cm.memory.export_session("plan1")
    reloaded = json.loads(json.dumps(data))          # must be JSON-serialisable as-is
    assert reloaded["session"]["session_id"] == "plan1"
    assert reloaded["journey_state"]["slots"]["destination"] == "ECY"
    assert reloaded["messages"] and reloaded["messages"][0]["role"] == "user"
    assert reloaded["journey_history"]
    assert {c["tool_name"] for c in reloaded["tool_calls"]} >= {"find_routes", "find_trips"}
    assert reloaded["llm_calls"] == []
    assert cm.memory.export_session("nope") is None


def test_purge_removes_old_session_and_keeps_recent(tmp_path):
    mm = MemoryManager(tmp_path / "p.db")
    for sid in ("stale", "fresh"):
        mm.create_session(sid)
        mm.add_message(sid, 1, "user", "hi")
        mm.update_slots(sid, source="MAJ", destination="WHF")
        mm.add_journey(sid, mm.get_state(sid))
        mm.log_tool_call(sid, 1, "find_routes", {}, "ok", {}, 1.0)
        mm.log_llm_call(sid, 1, "fake", True, 10.0)
    mm.conn.execute("UPDATE sessions SET last_active=? WHERE session_id='stale'",
                    ((datetime.now() - timedelta(days=60)).isoformat(timespec="seconds"),))
    mm.conn.commit()

    assert mm.sessions_older_than(30) == ["stale"]
    assert mm.purge_sessions(30) == 1
    for table in ("sessions", "messages", "journey_state", "journey_history",
                  "tool_calls", "llm_calls"):
        rows = [r[0] for r in mm.conn.execute(f"SELECT session_id FROM {table}")]
        assert rows == ["fresh"], f"{table} still holds {rows}"


def test_purge_rolls_back_if_one_delete_fails(tmp_path):
    """The spec requires a single transaction: a half-finished purge must leave no trace."""
    from unittest import mock

    from src import memory_manager as memory_module

    mm = MemoryManager(tmp_path / "atomic.db")
    mm.create_session("stale")
    mm.add_message("stale", 1, "user", "hi")
    mm.conn.execute("UPDATE sessions SET last_active=?",
                    ((datetime.now() - timedelta(days=99)).isoformat(timespec="seconds"),))
    mm.conn.commit()

    # fail on the last table, after messages and journey_state have already been deleted
    with mock.patch.object(memory_module, "SESSION_TABLES",
                           ("messages", "journey_state", "no_such_table")):
        with pytest.raises(sqlite3.OperationalError):
            mm.purge_sessions(30)

    assert mm.session_exists("stale")
    assert mm.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 1
    assert mm.conn.execute("SELECT COUNT(*) FROM journey_state").fetchone()[0] == 1


def test_purge_with_nothing_stale_is_a_no_op(tmp_path):
    mm = MemoryManager(tmp_path / "n.db")
    mm.create_session("fresh")
    assert mm.purge_sessions(30) == 0
    assert mm.session_exists("fresh")


# --------------------------------------------------------------- benchmark experiment
def test_benchmark_persistence_and_isolation_pass(tmp_path):
    from scripts import memory_benchmark as bench
    persistence = bench.measure_persistence(tmp_path / "b1.db")
    assert persistence["passed"]
    assert len(persistence["restarts"]) == bench.RESTARTS
    isolation = bench.measure_isolation(tmp_path / "b2.db")
    assert isolation["passed"] and isolation["leaked"] == []


def test_benchmark_report_shows_verdicts_and_percentiles(tmp_path, monkeypatch):
    from scripts import memory_benchmark as bench
    monkeypatch.setattr(bench, "ITERATIONS", 5)      # the shape is what matters here
    latency = bench.measure_latency(tmp_path / "b3.db")
    assert set(latency) == {"get_state", "save_state", "add_message", "build_llm_context"}
    report = bench.build_report(
        bench.machine(),
        bench.measure_persistence(tmp_path / "b4.db"),
        bench.measure_isolation(tmp_path / "b5.db"),
        latency, db_bytes=1024, rows=10)
    assert "**PASS**" in report and "FAIL" not in report
    assert "p50 (ms) | p95 (ms)" in report
    for operation in ("get_state", "save_state", "add_message"):
        assert f"`{operation}`" in report
