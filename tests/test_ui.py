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
