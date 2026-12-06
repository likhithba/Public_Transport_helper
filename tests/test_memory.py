"""Persistent memory tests (Member 3)."""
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
