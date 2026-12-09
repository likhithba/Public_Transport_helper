"""LLM context + LLM call log tests (Member 3, LLM slice B).

Covers the `build_llm_context` shape contracted in `src/llm_types.py`, the `llm_calls`
audit table, and the migration of a database created before that table existed.
"""
import sqlite3

from src.conversation_manager import ConversationManager
from src.memory_manager import MemoryManager, format_minutes

STOP_NAMES = {"MAJ": "Majestic", "ECY": "Electronic City", "WHF": "Whitefield"}

# the schema as it was before LLM slice B, used by the migration test
OLD_SCHEMA = """
CREATE TABLE sessions (session_id TEXT PRIMARY KEY, created_at TEXT NOT NULL,
                       last_active TEXT NOT NULL);
CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                       turn INTEGER NOT NULL, role TEXT NOT NULL, text TEXT NOT NULL,
                       intent TEXT, ts TEXT NOT NULL);
CREATE TABLE journey_state (session_id TEXT PRIMARY KEY, slots_json TEXT NOT NULL,
                            updated_at TEXT NOT NULL);
CREATE TABLE journey_history (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                              journey_json TEXT NOT NULL, status TEXT NOT NULL, ts TEXT NOT NULL);
CREATE TABLE tool_calls (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                         turn INTEGER NOT NULL, tool_name TEXT NOT NULL, args_json TEXT NOT NULL,
                         status TEXT NOT NULL, result_json TEXT, latency_ms REAL NOT NULL,
                         ts TEXT NOT NULL);
"""


# --------------------------------------------------------------- readable time
def test_format_minutes():
    assert format_minutes(540) == "9:00 AM"
    assert format_minutes(0) == "12:00 AM"
    assert format_minutes(720) == "12:00 PM"
    assert format_minutes(1085) == "6:05 PM"
    assert format_minutes(None) is None


# --------------------------------------------------------------- context
def test_context_uses_stop_names_and_readable_time(tmp_path):
    mm = MemoryManager(tmp_path / "c.db", stop_names=STOP_NAMES)
    sid = mm.create_session("ctx")
    mm.update_slots(sid, source="MAJ", destination="ECY", time_min=540, mode="bus")
    ctx = mm.build_llm_context(sid)
    assert ctx["state"]["source"] == "Majestic"          # names, not ids: the model reads these
    assert ctx["state"]["destination"] == "Electronic City"
    assert ctx["state"]["time"] == "9:00 AM"
    assert ctx["state"]["time_type"] == "depart"
    assert ctx["state"]["mode"] == "bus"
    assert ctx["state"]["optimise"] == "fastest"
    assert ctx["state"]["awaiting"] is None


def test_context_shape_matches_llm_types_contract(tmp_path):
    mm = MemoryManager(tmp_path / "shape.db", stop_names=STOP_NAMES)
    mm.create_session("shape")
    ctx = mm.build_llm_context("shape")
    assert set(ctx) == {"state", "recent_turns"}
    assert set(ctx["state"]) == {"source", "destination", "time", "time_type", "mode",
                                 "optimise", "awaiting"}


def test_context_follow_up_ends_with_latest_assistant_reply(tmp_path):
    cm = ConversationManager(db_path=tmp_path / "f.db")
    cm.handle("fu", "I want to travel from Majestic to Electronic City")
    cm.handle("fu", "Show me the next available bus")
    cm.memory.stop_names = dict(cm.data.stop_names)
    ctx = cm.memory.build_llm_context("fu", max_turns=4)
    assert ctx["state"]["source"] == "Majestic"
    assert ctx["state"]["destination"] == "Electronic City"
    assert ctx["recent_turns"][-1]["role"] == "assistant"
    assert ctx["recent_turns"][0]["role"] == "user"       # oldest first
    assert len(ctx["recent_turns"]) == 4


def test_context_respects_max_turns_and_truncates_text(tmp_path):
    mm = MemoryManager(tmp_path / "t.db", stop_names=STOP_NAMES)
    sid = mm.create_session("trunc")
    for turn in range(1, 6):
        mm.add_message(sid, turn, "user", f"question {turn} " + "x" * 400)
        mm.add_message(sid, turn, "assistant", f"answer {turn}")
    ctx = mm.build_llm_context(sid, max_turns=3)
    assert len(ctx["recent_turns"]) == 3
    assert ctx["recent_turns"][-1]["text"] == "answer 5"   # newest is last
    long_turns = [t for t in mm.build_llm_context(sid, max_turns=10)["recent_turns"]
                  if t["role"] == "user"]
    assert all(len(t["text"]) <= 300 for t in long_turns)


def test_context_empty_session_is_blank(tmp_path):
    mm = MemoryManager(tmp_path / "empty.db", stop_names=STOP_NAMES)
    ctx = mm.build_llm_context("never-seen")
    # the nullable slots carry nothing...
    assert ctx["state"]["source"] is None
    assert ctx["state"]["destination"] is None
    assert ctx["state"]["time"] is None
    assert ctx["state"]["awaiting"] is None
    # ...while the contract in src/llm_types.py gives these no None option
    assert ctx["state"]["time_type"] == "depart"
    assert ctx["state"]["mode"] == "any"
    assert ctx["state"]["optimise"] == "fastest"
    assert ctx["recent_turns"] == []
    # inspecting an unknown session must not create it
    assert not mm.session_exists("never-seen")


def test_context_falls_back_to_stop_ids_without_the_mapping(tmp_path):
    mm = MemoryManager(tmp_path / "noname.db")          # no stop_names injected
    sid = mm.create_session("raw")
    mm.update_slots(sid, source="MAJ")
    assert mm.build_llm_context(sid)["state"]["source"] == "MAJ"
    # a per-call mapping overrides the constructor's
    assert mm.build_llm_context(sid, stop_names=STOP_NAMES)["state"]["source"] == "Majestic"


# --------------------------------------------------------------- call log
def test_log_llm_call_records_a_successful_call(tmp_path):
    mm = MemoryManager(tmp_path / "ok.db")
    sid = mm.create_session("llm-ok")
    mm.log_llm_call(sid, 1, "meta/llama-3.1-8b-instruct", True, 412.5)
    (call,) = mm.get_llm_calls(sid)
    assert call["model"] == "meta/llama-3.1-8b-instruct"
    assert call["ok"] == 1 and call["used_fallback"] == 0
    assert call["latency_ms"] == 412.5 and call["error"] is None


def test_fallback_is_logged_and_appears_in_summary(tmp_path):
    mm = MemoryManager(tmp_path / "fb.db")
    sid = mm.create_session("llm-fb")
    mm.log_llm_call(sid, 1, "nvidia-model", ok=False, latency_ms=5000.0,
                    used_fallback=True, error="Timeout: read timed out")
    (call,) = mm.get_llm_calls(sid)
    assert call["ok"] == 0 and call["used_fallback"] == 1
    assert "Timeout" in call["error"]

    summary = mm.session_summary(sid)
    assert summary["llm_calls"] == 1
    assert summary["llm_failures"] == 1
    assert summary["llm_fallbacks"] == 1
    assert summary["llm_latency_median_ms"] is None      # no successful call to measure


def test_llm_stats_median_latency(tmp_path):
    mm = MemoryManager(tmp_path / "med.db")
    sid = mm.create_session("llm-med")
    for latency in (100.0, 200.0, 600.0):
        mm.log_llm_call(sid, 1, "m", True, latency)
    mm.log_llm_call(sid, 2, "m", False, 9999.0, used_fallback=True)   # excluded from median
    stats = mm.llm_stats(sid)
    assert stats["llm_calls"] == 4
    assert stats["llm_fallbacks"] == 1
    assert stats["llm_latency_median_ms"] == 200.0


def test_llm_calls_store_no_key_or_prompt(tmp_path):
    """The table must not be able to hold a secret: no key and no prompt column."""
    mm = MemoryManager(tmp_path / "safe.db")
    columns = {r["name"] for r in mm.conn.execute("PRAGMA table_info(llm_calls)")}
    assert columns == {"id", "session_id", "turn", "model", "ok", "latency_ms",
                       "used_fallback", "error", "ts"}
    sid = mm.create_session("safe")
    mm.log_llm_call(sid, 1, "m", False, 1.0, error="x" * 500)
    assert len(mm.get_llm_calls(sid)[0]["error"]) == 200     # long errors are truncated


def test_export_and_purge_include_llm_calls(tmp_path):
    mm = MemoryManager(tmp_path / "exp.db")
    sid = mm.create_session("llm-exp")
    mm.log_llm_call(sid, 1, "m", True, 50.0)
    exported = mm.export_session(sid)
    assert len(exported["llm_calls"]) == 1
    assert exported["llm_calls"][0]["model"] == "m"
    mm.purge_sessions(-1)                                   # cutoff in the future: purge all
    assert mm.conn.execute("SELECT COUNT(*) FROM llm_calls").fetchone()[0] == 0


# --------------------------------------------------------------- migration
def test_database_created_before_this_change_still_opens(tmp_path):
    """An old DB file gains llm_calls on open and keeps every existing row."""
    db = tmp_path / "legacy.db"
    legacy = sqlite3.connect(db)
    legacy.executescript(OLD_SCHEMA)
    legacy.execute("INSERT INTO sessions VALUES ('old-session','2026-01-01T00:00:00',"
                   "'2026-01-01T00:00:00')")
    legacy.execute("INSERT INTO messages(session_id, turn, role, text, intent, ts) "
                   "VALUES ('old-session',1,'user','Majestic to Whitefield','plan_journey',"
                   "'2026-01-01T00:00:00')")
    legacy.execute("INSERT INTO journey_state VALUES ('old-session',"
                   "'{\"source\": \"MAJ\", \"destination\": \"WHF\"}','2026-01-01T00:00:00')")
    legacy.commit()
    legacy.close()

    mm = MemoryManager(db, stop_names=STOP_NAMES)
    assert mm.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='llm_calls'").fetchone()

    state = mm.get_state("old-session")                     # existing data unchanged
    assert state["source"] == "MAJ" and state["destination"] == "WHF"
    assert len(mm.get_history("old-session")) == 1
    assert mm.build_llm_context("old-session")["state"]["destination"] == "Whitefield"

    mm.log_llm_call("old-session", 2, "m", True, 10.0)       # and the new table works
    assert mm.session_summary("old-session")["llm_calls"] == 1


# --------------------------------------------------------------- contract with llm_nlu
# These tests exist because the two halves of the LLM path are owned by different people:
# I produce the context and the call log, Ramesh consumes the context in src/llm_nlu.py.
# They guard the seam, not his parser.
def _nlu_parts():
    from src.entity_extractor import EntityExtractor
    from src.intent_classifier import IntentClassifier
    from src.route_service import RouteService, TransportData
    data = TransportData()
    return RouteService(data), EntityExtractor(data.alias_to_stop, data.stop_names), \
        IntentClassifier(), data


def test_build_llm_context_is_accepted_by_llm_nlu_parse(tmp_path):
    """My context dict must drive his parser, and reach the prompt as stop names."""
    import json as _json

    from src.llm_nlu import parse
    from src.llm_types import FakeLLM

    route_service, extractor, classifier, data = _nlu_parts()
    mm = MemoryManager(tmp_path / "seam.db", stop_names=dict(data.stop_names))
    sid = mm.create_session("seam")
    mm.update_slots(sid, source="MAJ", time_min=540, awaiting="destination")
    mm.add_message(sid, 1, "user", "I want to leave from Majestic at 9 am")
    mm.add_message(sid, 1, "assistant", "Where would you like to go?")

    context = mm.build_llm_context(sid)
    client = FakeLLM([_json.dumps({"intent": "plan_journey", "destination": "Whitefield"})])
    result = parse("to Whitefield", context, client, extractor, classifier,
                   route_service=route_service)

    assert result.source == "llm"
    assert result.entities.destination == "WHF"
    # the stored frame really was sent to the model, as names and a readable clock
    (_system, user_msg), = client.calls
    assert "Majestic" in user_msg and "MAJ" not in user_msg
    assert "9:00 AM" in user_msg
    assert '"awaiting": "destination"' in user_msg


def test_failed_llm_call_falls_back_and_is_logged(tmp_path):
    """The round trip the llm_calls table exists for: parse falls back, memory records it."""
    from src.llm_nlu import parse
    from src.llm_types import FakeLLM

    route_service, extractor, classifier, data = _nlu_parts()
    mm = MemoryManager(tmp_path / "fallback.db", stop_names=dict(data.stop_names))
    sid = mm.create_session("fb-seam")

    client = FakeLLM([TimeoutError("read timed out")])
    result = parse("Majestic to Whitefield at 9 am", mm.build_llm_context(sid), client,
                   extractor, classifier, route_service=route_service)
    assert result.source == "rules"                       # his parser degraded gracefully
    assert result.fallback_reason

    mm.log_llm_call(sid, 1, client.model, ok=(result.source == "llm"),
                    latency_ms=result.latency_ms,
                    used_fallback=(result.source == "rules"),
                    error=result.fallback_reason)
    summary = mm.session_summary(sid)
    assert summary["llm_calls"] == 1
    assert summary["llm_fallbacks"] == 1
    assert "llm_error" in mm.get_llm_calls(sid)[0]["error"]
