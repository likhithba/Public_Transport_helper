"""Execute the documented test cases (D4) and write real evidence files.

Run:  python scripts/run_evidence.py

Outputs (all generated from actual execution - do not hand-edit):
  evidence/transcripts/T01..T10.md   full turn-by-turn transcripts with tool calls
  evidence/test_results.md            test table: expected vs actual, PASS/FAIL
  evidence/tool_calls_log.csv         every tool call from the SQLite audit table
  evidence/evidence_memory.db         the SQLite memory used for the run

Pass/fail is decided by the check functions below against the real replies.
If a check fails it is recorded as FAIL - nothing is overwritten.
"""
from __future__ import annotations

import csv
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TRANSPORT_DEMO_NOW", "08:00")  # reproducible 'now'

from cli import run_turn  # noqa: E402
from src.conversation_manager import ConversationManager  # noqa: E402

EV = ROOT / "evidence"
DB = Path(os.getenv("EVIDENCE_DB_PATH", str(EV / "evidence_memory.db")))


def tools(r):
    return {c["tool"] for c in r.tool_calls}


# id, use case / type, capability, description, expected, turns, check(replies)->(bool, actual)
TESTS = [
    ("T01", "UC1 functional", "L1-L3, L4",
     "Complete request in one turn",
     "Route + schedule + compare tools called; ranked options with times, duration, fare",
     ["Bus from Majestic to Electronic City at 8:30 am"],
     lambda R: (R[0].action == "results" and {"find_routes", "find_trips", "compare_routes"} <= tools(R[0]),
                f"action={R[0].action}; tools={sorted(tools(R[0]))}")),
    ("T02", "UC2 functional", "L1-L3, L5",
     "Incomplete request -> clarification questions",
     "Asks for source, then time; never re-asks known slots; then shows results",
     ["I need to go to Whitefield", "from Majestic", "now"],
     lambda R: ([r.action for r in R] == ["ask_source", "ask_time", "results"],
                f"actions={[r.action for r in R]}")),
    ("T03", "UC3 functional (multi-turn memory)", "L4, L5",
     "Follow-ups reuse stored context; destination change keeps source and time",
     "Turn 4: source=Majestic, time=9:00 retained, destination=Whitefield, tools re-invoked",
     ["I want to travel from Majestic to Electronic City", "Show me the next available bus",
      "What if I leave at 9 AM?", "Change the destination to Whitefield"],
     lambda R: (R[3].state["source"] == "MAJ" and R[3].state["time_min"] == 540
                and R[3].state["destination"] == "WHF" and "find_routes" in tools(R[3])
                and R[1].intent == "next_departure",
                f"turn4 state src={R[3].state['source']} dst={R[3].state['destination']} "
                f"time_min={R[3].state['time_min']}; turn2 intent={R[1].intent}")),
    ("T04", "UC4 functional", "L4",
     "Preferences validated + route comparison",
     "validate_preference called; metro-only cheapest ranking; alternatives use compare_routes",
     ["Majestic to Electronic City at 8:30 am", "metro only, cheapest", "show me alternatives"],
     lambda R: (R[1].state["mode"] == "metro" and R[1].state["optimise"] == "cheapest"
                and "validate_preference" in tools(R[1]) and R[2].intent == "alternatives"
                and "compare_routes" in tools(R[2]),
                f"mode={R[1].state['mode']} optimise={R[1].state['optimise']}; "
                f"turn3 intent={R[2].intent} tools={sorted(tools(R[2]))}")),
    ("T05", "UC5 functional (persistence)", "L5",
     "Context survives an application restart; recall; new journey",
     "After restart, recall returns HSR Layout -> Whitefield; reset clears state",
     ["HSR Layout to Whitefield, arrive by 6 pm", "__RESTART__",
      "what was my last journey?", "start a new journey"],
     lambda R: ("HSR Layout" in R[1].text and "Whitefield" in R[1].text
                and R[2].action == "reset" and R[2].state["source"] is None,
                f"recall after restart contains HSR/Whitefield={'HSR Layout' in R[1].text}; "
                f"reset action={R[2].action}")),
    ("T06", "Negative", "L1-L3 validation",
     "Unknown location and same source/destination",
     "Unknown stop reported with suggestion; not stored; same-stop journey rejected without tool call",
     ["from Mars to Whitefield at 9 am", "Majestic to Majestic"],
     lambda R: ("couldn't find a stop" in R[0].text and R[0].state["source"] is None
                and "both **Majestic**" in R[1].text and "find_routes" not in tools(R[1]),
                f"turn1 source stored={R[0].state['source']}; turn2 tools={sorted(tools(R[1]))}")),
    ("T07", "Negative", "L1-L3 validation, L5",
     "Invalid time keeps existing context",
     "'25:70' rejected; source/destination remain in memory; valid time then works",
     ["Majestic to Whitefield", "at 25:70", "9:15 am"],
     lambda R: ("not a valid time" in R[1].text and R[1].state["destination"] == "WHF"
                and R[2].action == "results",
                f"turn2 dst kept={R[1].state['destination']}; turn3 action={R[2].action}")),
    ("T08", "Edge (unavailable schedule)", "L4",
     "No service late at night",
     "Schedule tool returns 0 trips; assistant says so and gives first departure; nothing invented",
     ["Majestic to Electronic City at 11:30 pm"],
     lambda R: (R[0].action == "no_schedule" and "first departure" in R[0].text,
                f"action={R[0].action}")),
    ("T09", "Edge (unavailable route)", "L4",
     "No route for the requested mode",
     "No metro route Hebbal -> Airport; suggests any mode",
     ["Hebbal to Airport by metro at 9 am"],
     lambda R: (R[0].action == "no_route" and "any mode" in R[0].text, f"action={R[0].action}")),
    ("T10", "Edge (empty / unsupported / gibberish)", "L1-L3",
     "Controlled responses to out-of-scope input",
     "Empty -> input error; booking -> refusal; gibberish -> fallback",
     ["<empty>", "book a ticket for me", "asdf qwerty"],
     lambda R: ([r.action for r in R] == ["input_error", "refuse_unsupported", "fallback"],
                f"actions={[r.action for r in R]}")),
]


def main():
    (EV / "transcripts").mkdir(parents=True, exist_ok=True)
    if DB.exists():
        DB.unlink()
    rows = []
    for tid, kind, cap, desc, expected, turns, check in TESTS:
        cm = ConversationManager(DB)
        sid = cm.start_session(f"evidence-{tid.lower()}")
        lines = [f"# {tid} - {desc}", f"Type: {kind} · Capability: {cap}",
                 f"Recorded {datetime.now().isoformat(timespec='seconds')} by scripts/run_evidence.py "
                 f"(real execution, unedited). Demo clock: {os.environ['TRANSPORT_DEMO_NOW']}.",
                 "_All transport data is simulated demonstration data._\n"]
        replies = []
        for t in turns:
            if t == "__RESTART__":
                cm.memory.close()
                cm = ConversationManager(DB)  # new process-equivalent: all in-memory state discarded
                lines.append("---\n**[Application restarted - new ConversationManager, same SQLite DB "
                             f"and session id `{sid}`]**\n---\n")
                continue
            replies.append(run_turn(cm, sid, "" if t == "<empty>" else t, lines))
        try:
            ok, actual = check(replies)
        except Exception as e:
            ok, actual = False, f"check raised {type(e).__name__}: {e}"
        lines.append(f"\n**Result: {'PASS' if ok else 'FAIL'}** - {actual}")
        (EV / "transcripts" / f"{tid}.md").write_text("\n".join(lines), encoding="utf-8")
        rows.append((tid, kind, cap, " / ".join(turns), expected, actual, "PASS" if ok else "FAIL",
                     f"evidence/transcripts/{tid}.md"))
        cm.memory.close()
        print(f"{tid}: {'PASS' if ok else 'FAIL'} - {actual}")

    md = ["# Test results (generated by scripts/run_evidence.py)",
          f"Run at {datetime.now().isoformat(timespec='seconds')} · demo clock "
          f"{os.environ['TRANSPORT_DEMO_NOW']}\n",
          "| Test ID | Type | Capability | Input / context | Expected | Actual | Pass/Fail | Evidence |",
          "|---|---|---|---|---|---|---|---|"]
    md += ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows]
    md.append(f"\n**Summary:** {sum(r[6] == 'PASS' for r in rows)}/{len(rows)} passed.")
    (EV / "test_results.md").write_text("\n".join(md), encoding="utf-8")

    cm = ConversationManager(DB)
    with open(EV / "tool_calls_log.csv", "w", newline="", encoding="utf-8") as f:
        cur = cm.memory.conn.execute("SELECT * FROM tool_calls ORDER BY id")
        w = csv.writer(f)
        w.writerow([d[0] for d in cur.description])
        w.writerows(cur.fetchall())
    cm.memory.close()
    print(f"\nWrote {EV / 'test_results.md'}")


if __name__ == "__main__":
    main()
