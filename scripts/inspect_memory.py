"""Memory inspector (owner: Member 3 - Nishtala Mythili).

Shows exactly what the L5 SQLite memory holds, so persistence can be demonstrated
without opening a database browser. Output is Markdown and can be pasted straight into
`evidence/memory_inspection.md`.

Run:
  python scripts/inspect_memory.py --list
  python scripts/inspect_memory.py --session evidence-t05
  python scripts/inspect_memory.py --session evidence-t05 --export out.json
  python scripts/inspect_memory.py --purge 30            # dry run, deletes nothing
  python scripts/inspect_memory.py --purge 30 --yes      # actually deletes
  python scripts/inspect_memory.py --db evidence/evidence_memory.db --list

Purging is destructive, so it never happens without `--yes`.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from database.database import DEFAULT_DB_PATH  # noqa: E402
from src.memory_manager import MemoryManager, format_minutes  # noqa: E402

MAX_MESSAGES = 20
MAX_TOOL_CALLS = 20


def load_stop_names() -> dict[str, str]:
    """Stop id -> name, so the report reads "Majestic" instead of "MAJ".

    The transport CSVs are optional here: the inspector must still work on a database
    copied to a machine without the dataset.
    """
    try:
        from src.route_service import TransportData
        return dict(TransportData().stop_names)
    except Exception:
        return {}


def _cell(text: str, width: int = 120) -> str:
    """One Markdown table cell: no pipes, no newlines, truncated."""
    flat = " ".join(str(text).split()).replace("|", "/")
    return flat[:width] + ("..." if len(flat) > width else "")


def _name(stop_names: dict[str, str], stop_id):
    if not stop_id:
        return "-"
    return stop_names.get(stop_id, stop_id)


def render_sessions(memory: MemoryManager) -> str:
    sessions = memory.list_sessions()
    if not sessions:
        return "No sessions stored.\n"
    lines = ["## Sessions",
             "",
             "| Session | Created | Last active | Turns | Journeys | Tool calls | LLM calls |",
             "|---|---|---|---:|---:|---:|---:|"]
    lines += [
        f"| `{s['session_id']}` | {s['created_at']} | {s['last_active']} | {s['turns']} "
        f"| {s['journeys']} | {s['tool_calls']} | {s['llm_calls']} |"
        for s in sessions
    ]
    lines += ["", f"{len(sessions)} session(s)."]
    return "\n".join(lines) + "\n"


def render_session(memory: MemoryManager, session_id: str,
                   stop_names: dict[str, str]) -> str:
    summary = memory.session_summary(session_id)
    if summary is None:
        return f"Session `{session_id}` not found.\n"

    state = summary["current_state"]
    lines = [f"## Session `{session_id}`",
             "",
             f"- Created: {summary['created_at']}",
             f"- Last active: {summary['last_active']}",
             f"- Turns: {summary['turns']} ({summary['messages']} messages)",
             f"- Journeys recorded: {summary['journeys']}",
             f"- Tool calls: {summary['tool_calls']} ({summary['tool_errors']} error(s))",
             f"- LLM calls: {summary['llm_calls']} "
             f"({summary['llm_failures']} failed, {summary['llm_fallbacks']} fell back to rules)",
             f"- Median LLM latency: "
             f"{summary['llm_latency_median_ms'] if summary['llm_latency_median_ms'] is not None else 'n/a'}"
             " ms",
             "",
             "### Current journey state (working memory)",
             "",
             "| Slot | Stored value |",
             "|---|---|",
             f"| source | {_name(stop_names, state['source'])} |",
             f"| destination | {_name(stop_names, state['destination'])} |",
             f"| time | {format_minutes(state['time_min']) or '-'} ({state['time_type']}) |",
             f"| mode | {state['mode']} |",
             f"| optimise | {state['optimise']} |",
             f"| awaiting | {state['awaiting'] or '-'} |",
             f"| last results | {len(state['last_results'])} itinerary summary/ies |",
             ""]

    history = memory.get_history(session_id, limit=MAX_MESSAGES)
    lines += ["### Messages (most recent last)", ""]
    if history:
        lines += ["| Turn | Role | Intent | Text |", "|---:|---|---|---|"]
        lines += [
            f"| {m['turn']} | {m['role']} | {m['intent'] or '-'} | {_cell(m['text'])} |"
            for m in history
        ]
    else:
        lines.append("None.")
    lines.append("")

    journeys = memory.get_journeys(session_id, limit=MAX_MESSAGES)
    lines += ["### Journey history (episodic memory)", ""]
    if journeys:
        lines += ["| # | Source | Destination | Time | Mode | Status | Recorded |",
                  "|---:|---|---|---|---|---|---|"]
        # get_journeys returns newest first; number them oldest-first for reading
        for n, j in enumerate(reversed(journeys), start=1):
            frame = j["journey"]
            lines.append(
                f"| {n} | {_name(stop_names, frame.get('source'))} "
                f"| {_name(stop_names, frame.get('destination'))} "
                f"| {format_minutes(frame.get('time_min')) or '-'} "
                f"| {frame.get('mode') or '-'} | {j['status']} | {j['ts']} |")
    else:
        lines.append("None.")
    lines.append("")

    calls = memory.get_tool_calls(session_id)
    lines += ["### Tool calls (L4 audit)", ""]
    if calls:
        lines += ["| Turn | Tool | Status | Latency (ms) |", "|---:|---|---|---:|"]
        lines += [f"| {c['turn']} | {c['tool_name']} | {c['status']} | {c['latency_ms']:.2f} |"
                  for c in calls[:MAX_TOOL_CALLS]]
        if len(calls) > MAX_TOOL_CALLS:
            lines.append(f"\n({len(calls) - MAX_TOOL_CALLS} more not shown.)")
    else:
        lines.append("None.")
    lines.append("")

    llm_calls = memory.get_llm_calls(session_id)
    lines += ["### LLM calls", ""]
    if llm_calls:
        lines += ["| Turn | Model | OK | Latency (ms) | Fallback | Error |",
                  "|---:|---|---|---:|---|---|"]
        lines += [
            f"| {c['turn']} | {c['model']} | {'yes' if c['ok'] else 'no'} "
            f"| {c['latency_ms']:.2f} | {'yes' if c['used_fallback'] else 'no'} "
            f"| {c['error'] or '-'} |"
            for c in llm_calls
        ]
    else:
        lines.append("None (the assistant ran in rules mode).")
    lines.append("")
    return "\n".join(lines)


def render_purge(memory: MemoryManager, days: float, confirmed: bool) -> str:
    stale = memory.sessions_older_than(days)
    lines = [f"## Purge sessions inactive for more than {days} day(s)", ""]
    if not stale:
        lines += ["Nothing to purge.", ""]
        return "\n".join(lines)
    lines += [f"- {len(stale)} session(s) match:"]
    lines += [f"  - `{sid}`" for sid in stale]
    lines.append("")
    if not confirmed:
        lines += ["**Dry run - nothing was deleted.** Re-run with `--yes` to delete.", ""]
        return "\n".join(lines)
    removed = memory.purge_sessions(days)
    lines += [f"**Deleted {removed} session(s)** and all their messages, journey state, "
              "journey history, tool calls and LLM calls.", ""]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="inspect_memory.py",
        description="Inspect, export or purge the SQLite conversation memory.")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH),
                        help="database file to inspect (default: the app's own memory)")
    parser.add_argument("--list", action="store_true", help="list all stored sessions")
    parser.add_argument("--session", metavar="ID", help="show one session in full")
    parser.add_argument("--export", metavar="FILE",
                        help="write the --session data to FILE as JSON")
    parser.add_argument("--purge", metavar="DAYS", type=float,
                        help="delete sessions inactive for more than DAYS days")
    parser.add_argument("--yes", action="store_true",
                        help="confirm the purge (without it, --purge is a dry run)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # --export is checked before the "nothing to do" branch, so that `--export FILE`
    # on its own reports the missing --session instead of printing the help text.
    if args.export and not args.session:
        print("--export needs --session ID")
        return 2
    if not (args.list or args.session or args.purge is not None):
        parser.print_help()
        return 1

    db_path = Path(args.db)
    if not db_path.exists():
        # get_connection would silently create an empty database, which looks like
        # "memory lost" rather than "wrong path".
        print(f"Database not found: {db_path}")
        return 2

    memory = MemoryManager(db_path, stop_names=load_stop_names())
    try:
        print(f"# Memory inspection - `{db_path}`\n")
        if args.list:
            print(render_sessions(memory))
        if args.session:
            print(render_session(memory, args.session, memory.stop_names))
            if args.export:
                data = memory.export_session(args.session)
                if data is None:
                    print(f"Nothing to export: session `{args.session}` not found.")
                    return 2
                out = Path(args.export)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
                print(f"Exported session `{args.session}` to `{out}` "
                      f"({len(data['messages'])} messages, {len(data['tool_calls'])} tool calls).")
        if args.purge is not None:
            print(render_purge(memory, args.purge, args.yes))
    finally:
        memory.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
