"""Streamlit UI smoke test using Streamlit's AppTest harness."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_ui_chat_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("JOURNEY_DB_PATH", str(tmp_path / "ui.db"))
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    at.chat_input[0].set_value("Majestic to Whitefield at 9 am").run()
    assert not at.exception
    texts = " ".join(m.markdown[0].value for m in at.chat_message if m.markdown)
    assert "B102" in texts


def test_sidebar_lists_stored_sessions(tmp_path, monkeypatch):
    """The session picker is fed by MemoryManager.list_sessions (Mythili)."""
    import streamlit as st

    from src.memory_manager import MemoryManager

    # get_manager() is @st.cache_resource, and that cache outlives a single AppTest run,
    # so without this the app would keep reading the previous test's database.
    st.cache_resource.clear()

    db = tmp_path / "sessions.db"
    monkeypatch.setenv("JOURNEY_DB_PATH", str(db))
    seed = MemoryManager(db)
    for session_id in ("older-trip", "newer-trip"):
        seed.create_session(session_id)
        seed.add_message(session_id, 1, "user", "Majestic to Whitefield at 9 am")
    seed.conn.execute("UPDATE sessions SET last_active='2026-01-01T08:00:00' "
                      "WHERE session_id='older-trip'")
    seed.conn.commit()
    seed.close()

    at = AppTest.from_file(APP, default_timeout=30)
    at.query_params["session"] = "older-trip"
    at.run()
    assert not at.exception

    picker = at.selectbox[0]
    assert picker.value == "older-trip"              # the URL decides what is shown
    labels = " ".join(str(o) for o in picker.options)
    assert "older-trip" in labels and "newer-trip" in labels
    assert "1 turn(s)" in labels                     # the count comes from list_sessions


def test_sidebar_picker_switches_session(tmp_path, monkeypatch):
    """Choosing another session repoints the URL, which is how the app resumes."""
    import streamlit as st

    from src.memory_manager import MemoryManager

    st.cache_resource.clear()
    db = tmp_path / "switch.db"
    monkeypatch.setenv("JOURNEY_DB_PATH", str(db))
    seed = MemoryManager(db)
    for session_id in ("trip-a", "trip-b"):
        seed.create_session(session_id)
        seed.add_message(session_id, 1, "user", f"hello from {session_id}")
    seed.close()

    at = AppTest.from_file(APP, default_timeout=30)
    at.query_params["session"] = "trip-a"
    at.run()
    assert not at.exception

    at.selectbox[0].set_value("trip-b").run()
    assert not at.exception
    assert at.query_params["session"] == "trip-b"
    shown = " ".join(m.markdown[0].value for m in at.chat_message if m.markdown)
    assert "hello from trip-b" in shown
