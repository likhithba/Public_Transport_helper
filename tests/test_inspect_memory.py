"""Memory inspector CLI tests (Member 3).

`main([...])` is called directly with a temporary database, so no subprocess is needed
and the real `database/conversation_memory.db` is never touched.
"""
from datetime import datetime, timedelta

from scripts.inspect_memory import main
from src.conversation_manager import ConversationManager
from src.memory_manager import MemoryManager


def _db_with_journey(tmp_path, session_id="t05-like"):
    """Reproduce evidence test T05: plan, restart, recall, then start a new journey."""
    db = tmp_path / "inspect.db"
    cm = ConversationManager(db)
    cm.start_session(session_id)
    cm.handle(session_id, "HSR Layout to Whitefield, arrive by 6 pm")
    cm.memory.close()
    cm = ConversationManager(db)                 # application restart, same SQLite file
    cm.handle(session_id, "what was my last journey?")
    cm.handle(session_id, "start a new journey")
    cm.memory.close()
    return db


def _stale_db(tmp_path):
    db = tmp_path / "stale.db"
    mm = MemoryManager(db)
    for sid in ("stale", "fresh"):
        mm.create_session(sid)
        mm.add_message(sid, 1, "user", "hi")
    mm.conn.execute("UPDATE sessions SET last_active=? WHERE session_id='stale'",
                    ((datetime.now() - timedelta(days=90)).isoformat(timespec="seconds"),))
    mm.conn.commit()
    mm.close()
    return db


# --------------------------------------------------------------- listing
def test_list_shows_every_session(tmp_path, capsys):
    db = _db_with_journey(tmp_path)
    assert main(["--db", str(db), "--list"]) == 0
    out = capsys.readouterr().out
    assert "## Sessions" in out
    assert "t05-like" in out
    assert "1 session(s)." in out


def test_list_on_empty_database(tmp_path, capsys):
    db = tmp_path / "blank.db"
    MemoryManager(db).close()
    assert main(["--db", str(db), "--list"]) == 0
    assert "No sessions stored." in capsys.readouterr().out


# --------------------------------------------------------------- one session
def test_inspect_session_shows_journey_and_reset(tmp_path, capsys):
    """The delta-spec scenario: the T05 journey and its reset must both be visible."""
    db = _db_with_journey(tmp_path)
    assert main(["--db", str(db), "--session", "t05-like"]) == 0
    out = capsys.readouterr().out
    assert "HSR Layout" in out and "Whitefield" in out      # stop names, not HSR/WHF ids
    assert "6:00 PM" in out                                 # readable time, not 1080
    assert "### Journey history (episodic memory)" in out
    assert "closed" in out                                  # the reset was recorded
    assert "### Tool calls (L4 audit)" in out
    assert "find_routes" in out
    assert "awaiting | source" in out                       # state after the reset


def test_inspect_session_reports_multiline_replies_on_one_row(tmp_path, capsys):
    db = _db_with_journey(tmp_path)
    main(["--db", str(db), "--session", "t05-like"])
    out = capsys.readouterr().out
    table = out.split("### Messages (most recent last)")[1].split("### Journey history")[0]
    rows = [line for line in table.splitlines() if line.startswith("|")]
    assert all(line.endswith("|") for line in rows)         # no reply broke the table
    assert len(rows) == 2 + 6                               # header + separator + 3 turns


def test_inspect_unknown_session(tmp_path, capsys):
    db = _db_with_journey(tmp_path)
    assert main(["--db", str(db), "--session", "ghost"]) == 0
    assert "not found" in capsys.readouterr().out


def test_missing_database_is_reported_not_created(tmp_path, capsys):
    missing = tmp_path / "nope.db"
    assert main(["--db", str(missing), "--list"]) == 2
    assert "Database not found" in capsys.readouterr().out
    assert not missing.exists()


# --------------------------------------------------------------- export
def test_export_writes_json(tmp_path, capsys):
    import json
    db = _db_with_journey(tmp_path)
    out_file = tmp_path / "out" / "session.json"
    assert main(["--db", str(db), "--session", "t05-like", "--export", str(out_file)]) == 0
    assert "Exported session" in capsys.readouterr().out
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["session"]["session_id"] == "t05-like"
    assert data["messages"] and data["journey_history"]
    assert "llm_calls" in data


def test_export_without_session_is_rejected(tmp_path, capsys):
    db = _db_with_journey(tmp_path)
    assert main(["--db", str(db), "--export", str(tmp_path / "x.json")]) == 2
    assert "--export needs --session" in capsys.readouterr().out


# --------------------------------------------------------------- purge
def test_purge_without_yes_is_a_dry_run(tmp_path, capsys):
    db = _stale_db(tmp_path)
    assert main(["--db", str(db), "--purge", "30"]) == 0
    out = capsys.readouterr().out
    assert "1 session(s) match" in out and "`stale`" in out
    assert "Dry run - nothing was deleted." in out

    mm = MemoryManager(db)                                  # nothing was deleted
    assert mm.session_exists("stale") and mm.session_exists("fresh")
    mm.close()


def test_purge_with_yes_deletes_only_stale_sessions(tmp_path, capsys):
    db = _stale_db(tmp_path)
    assert main(["--db", str(db), "--purge", "30", "--yes"]) == 0
    assert "Deleted 1 session(s)" in capsys.readouterr().out

    mm = MemoryManager(db)
    assert not mm.session_exists("stale")
    assert mm.session_exists("fresh")
    assert [r[0] for r in mm.conn.execute("SELECT session_id FROM messages")] == ["fresh"]
    mm.close()


def test_purge_with_nothing_stale(tmp_path, capsys):
    db = _stale_db(tmp_path)
    assert main(["--db", str(db), "--purge", "3650"]) == 0
    assert "Nothing to purge." in capsys.readouterr().out


# --------------------------------------------------------------- argument handling
def test_no_arguments_prints_help(tmp_path, capsys):
    assert main([]) == 1
    assert "usage" in capsys.readouterr().out.lower()
