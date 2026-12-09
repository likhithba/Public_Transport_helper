"""Command-line interface + scripted transcript recorder.

Interactive:   python cli.py --session demo
Scripted run:  python cli.py --session uc3 --script scenarios/uc3_follow_ups.txt --out evidence/transcripts/uc3.md

A script file has one user message per line ('#' lines are comments,
'<empty>' sends an empty message). The transcript records, for every turn,
the real intent, the decision-engine action, the tool calls (with latency)
and the journey state read back from SQLite.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from src.config import load_env

load_env()

from src.conversation_manager import ConversationManager  # noqa: E402
from src.response_generator import describe_state  # noqa: E402


def run_turn(cm, sid, text, lines):
    reply = cm.handle(sid, text)
    lines.append(f"### Turn {reply.turn}\n")
    lines.append(f"**User:** {text if text else '<empty>'}\n")
    lines.append(f"**Assistant:**\n\n{reply.text}\n")
    lines.append(f"- intent: `{reply.intent}` (confidence {reply.confidence}) · action: `{reply.action}`")
    nlu = f"- parser: `{reply.nlu_source}`"
    if reply.nlu_source == "llm" or reply.fallback_reason:
        nlu += f" ({reply.nlu_latency_ms} ms)"
    if reply.fallback_reason:
        nlu += f" · fell back to rules: `{reply.fallback_reason}`"
    lines.append(nlu)
    if reply.entities:
        lines.append(f"- entities: `{json.dumps(reply.entities)}`")
    for c in reply.tool_calls:
        lines.append(f"- tool call: `{c['tool']}` args={json.dumps(c['args'], default=str)} "
                     f"ok={c['ok']} result={json.dumps(c['result'], default=str)[:160]} "
                     f"({c['latency_ms']} ms)")
    lines.append(f"- journey state after turn (from SQLite): "
                 f"{describe_state(cm.memory.get_state(sid), cm.data.stop_names)}\n")
    return reply


def main(argv=None):
    ap = argparse.ArgumentParser(description="P38 Journey Helper CLI")
    ap.add_argument("--session", default=None, help="session id to create or resume")
    ap.add_argument("--script", help="file with one user message per line")
    ap.add_argument("--out", help="write a markdown transcript here")
    ap.add_argument("--db", default=None, help="SQLite path (default database/conversation_memory.db)")
    ap.add_argument("--nlu", choices=["rules", "llm"], default=None,
                    help="parser to use (default: NLU_MODE from .env, else rules)")
    a = ap.parse_args(argv)

    cm = ConversationManager(a.db, nlu_mode=a.nlu)
    sid = cm.start_session(a.session)
    lines = [f"# Transcript - session `{sid}`",
             f"Recorded {datetime.now().isoformat(timespec='seconds')} by cli.py (real execution, unedited).",
             "_All transport data is simulated demonstration data._\n"]

    if a.script:
        for raw in Path(a.script).read_text(encoding="utf-8").splitlines():
            if raw.startswith("#") or not raw.strip():
                continue
            text = "" if raw.strip() == "<empty>" else raw.strip()
            r = run_turn(cm, sid, text, lines)
            print(f"\nYou: {text}\nBot: {r.text}")
    else:
        print(f"Session {sid}. Type 'quit' to exit.")
        while True:
            try:
                text = input("\nYou: ")
            except (EOFError, KeyboardInterrupt):
                break
            if text.strip().lower() in {"quit", "exit"}:
                break
            r = run_turn(cm, sid, text, lines)
            print(f"Bot: {r.text}")
            print(f"   [parser] {r.nlu_source}" + (f" (fallback: {r.fallback_reason})" if r.fallback_reason else ""))
            for c in r.tool_calls:
                print(f"   [tool] {c['tool']} ok={c['ok']} ({c['latency_ms']} ms)")

    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text("\n".join(lines), encoding="utf-8")
        print(f"\nTranscript written to {a.out}")


if __name__ == "__main__":
    sys.exit(main())
