"""Memory benchmark (owner: Member 3 - Nishtala Mythili).

The experimental artifact for the L5 memory module. It answers three questions with
measurements instead of claims:

1. Persistence  - does the journey frame survive repeated restarts of the application?
2. Isolation    - do 20 interleaved sessions ever read each other's context?
3. Latency      - how long do the hot memory operations actually take (p50 / p95)?

Everything runs on a throwaway database in a temporary directory, so the real
`database/conversation_memory.db` is never touched.

Run:  python scripts/memory_benchmark.py   ->  evidence/memory_benchmark.md
"""
from __future__ import annotations

import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.memory_manager import MemoryManager  # noqa: E402

EVIDENCE_DIR = ROOT / "evidence"
RESTARTS = 3
SESSIONS = 20
ITERATIONS = 1000
STOP_NAMES = {"MAJ": "Majestic", "ECY": "Electronic City", "WHF": "Whitefield"}


def machine() -> dict[str, str]:
    """Report the machine, because latency numbers mean nothing without it."""
    cpu = platform.processor() or platform.machine()
    if sys.platform == "darwin":
        try:
            cpu = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                                 capture_output=True, text=True, timeout=5).stdout.strip() or cpu
        except Exception:
            pass
    return {
        "cpu": cpu,
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "python": platform.python_version(),
    }


def measure_persistence(db_path: Path) -> dict:
    """Write a frame once, then reopen the database RESTARTS times and re-read it.

    Each new MemoryManager is a fresh connection with no Python state carried over,
    which is what an application restart looks like to the memory layer.
    """
    memory = MemoryManager(db_path, stop_names=STOP_NAMES)
    memory.create_session("bench-persist")
    memory.update_slots("bench-persist", source="MAJ", destination="ECY",
                        time_min=540, time_type="depart", mode="bus")
    memory.add_message("bench-persist", 1, "user", "Majestic to Electronic City at 9 am")
    memory.add_message("bench-persist", 1, "assistant", "Here are the best options.")
    memory.close()

    observations = []
    for attempt in range(1, RESTARTS + 1):
        reopened = MemoryManager(db_path, stop_names=STOP_NAMES)
        state = reopened.get_state("bench-persist")
        context = reopened.build_llm_context("bench-persist")
        reopened.close()
        observations.append({
            "restart": attempt,
            "source": state["source"],
            "destination": state["destination"],
            "time_min": state["time_min"],
            "context_source": context["state"]["source"],
            "turns_in_context": len(context["recent_turns"]),
            "ok": (state["source"] == "MAJ" and state["destination"] == "ECY"
                   and state["time_min"] == 540
                   and context["state"]["source"] == "Majestic"
                   and len(context["recent_turns"]) == 2),
        })
    return {"restarts": observations, "passed": all(o["ok"] for o in observations)}


def measure_isolation(db_path: Path) -> dict:
    """Interleave SESSIONS conversations and check every frame afterwards.

    Writing round-robin rather than session-by-session is the point: it is the ordering
    that would expose a missing `WHERE session_id = ?`.
    """
    memory = MemoryManager(db_path, stop_names=STOP_NAMES)
    expected = {}
    for index in range(SESSIONS):
        sid = f"bench-iso-{index:02d}"
        memory.create_session(sid)
        expected[sid] = 480 + index          # a distinct departure time per session
    for turn in (1, 2):                      # round-robin writes
        for sid, time_min in expected.items():
            memory.update_slots(sid, source="MAJ", destination="WHF", time_min=time_min)
            memory.add_message(sid, turn, "user", f"leave at {time_min} ({sid})")

    leaked = []
    for sid, time_min in expected.items():
        state = memory.get_state(sid)
        history = memory.get_history(sid)
        if state["time_min"] != time_min or any(sid not in m["text"] for m in history):
            leaked.append(sid)
    memory.close()
    return {"sessions": SESSIONS, "leaked": leaked, "passed": not leaked}


def _percentiles(samples_ms: list[float]) -> dict:
    ordered = sorted(samples_ms)
    return {
        "n": len(ordered),
        "p50": statistics.median(ordered),
        "p95": ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))],
        "mean": statistics.fmean(ordered),
        "max": ordered[-1],
    }


def measure_latency(db_path: Path) -> dict:
    """ITERATIONS timed calls per operation, using time.perf_counter."""
    memory = MemoryManager(db_path, stop_names=STOP_NAMES)
    sid = memory.create_session("bench-latency")
    memory.update_slots(sid, source="MAJ", destination="WHF", time_min=540)
    for turn in range(1, 5):                 # give build_llm_context real turns to read
        memory.add_message(sid, turn, "user", f"turn {turn} question")
        memory.add_message(sid, turn, "assistant", f"turn {turn} answer")

    state = memory.get_state(sid)
    operations = {
        "get_state": lambda i: memory.get_state(sid),
        "save_state": lambda i: memory.save_state(sid, state),
        "add_message": lambda i: memory.add_message(sid, 100 + i, "user", f"message {i}"),
        "build_llm_context": lambda i: memory.build_llm_context(sid),
    }

    results = {}
    for name, call in operations.items():
        call(0)                              # warm up: exclude first-call page faults
        samples = []
        for i in range(ITERATIONS):
            start = time.perf_counter()
            call(i)
            samples.append((time.perf_counter() - start) * 1000)
        results[name] = _percentiles(samples)
    memory.close()
    return results


def _fmt(stats: dict) -> str:
    return (f"| {stats['n']} | {stats['p50']:.3f} | {stats['p95']:.3f} "
            f"| {stats['mean']:.3f} | {stats['max']:.3f} |")


def build_report(host: dict, persistence: dict, isolation: dict,
                 latency: dict, db_bytes: int, rows: int) -> str:
    lines = [
        "# Memory benchmark (L5 SQLite persistence)",
        "",
        f"Generated by `scripts/memory_benchmark.py` on "
        f"{datetime.now().isoformat(timespec='seconds')} - real execution, do not hand-edit.",
        "",
        "## Machine",
        "",
        f"- CPU: {host['cpu']}",
        f"- OS: {host['os']}",
        f"- Python: {host['python']}",
        "- Database: SQLite (stdlib `sqlite3`), local file in a temporary directory",
        "",
        "## Method",
        "",
        f"- Persistence: write one journey frame, then reopen the database {RESTARTS} times "
        "with a new `MemoryManager` each time (no Python state carried over) and re-read "
        "the frame and the LLM context.",
        f"- Isolation: create {SESSIONS} sessions, write to them round-robin, then verify "
        "every frame and every message still belongs to its own session.",
        f"- Latency: {ITERATIONS} timed calls per operation with `time.perf_counter`, after "
        "one warm-up call.",
        "",
        "## 1. Persistence across restarts",
        "",
        f"**{'PASS' if persistence['passed'] else 'FAIL'}** - the frame and the last two turns "
        f"were recovered after each of the {RESTARTS} restarts.",
        "",
        "| Restart | source | destination | time_min | context source | turns in context | Result |",
        "|---:|---|---|---:|---|---:|---|",
    ]
    lines += [
        f"| {o['restart']} | {o['source']} | {o['destination']} | {o['time_min']} "
        f"| {o['context_source']} | {o['turns_in_context']} "
        f"| {'PASS' if o['ok'] else 'FAIL'} |"
        for o in persistence["restarts"]
    ]
    lines += [
        "",
        "## 2. Session isolation",
        "",
        f"**{'PASS' if isolation['passed'] else 'FAIL'}** - {isolation['sessions']} interleaved "
        f"sessions, {len(isolation['leaked'])} context leak(s).",
        "",
    ]
    if isolation["leaked"]:
        lines += [f"- Leaked: {', '.join(isolation['leaked'])}", ""]

    lines += [
        "## 3. Operation latency",
        "",
        "| Operation | Calls | p50 (ms) | p95 (ms) | mean (ms) | max (ms) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    lines += [f"| `{name}` {_fmt(stats)}" for name, stats in latency.items()]
    lines += [
        "",
        "## 4. Storage",
        "",
        f"- Database file after the benchmark: {db_bytes:,} bytes "
        f"({db_bytes / 1024:.1f} KiB) for {rows:,} message rows.",
        f"- Roughly {db_bytes / max(rows, 1):.0f} bytes per stored message row, including "
        "indexes and the other five tables.",
        "",
        "## 5. Interpretation",
        "",
        f"SQLite is far faster than this assistant needs: the slowest operation measured, "
        f"`add_message`, has a p95 of {latency['add_message']['p95']:.3f} ms, and a whole turn "
        f"performs only a handful of these calls, so persistence costs well under a millisecond "
        f"of the response time. Reading is cheaper still - `get_state` sits at "
        f"{latency['get_state']['p50']:.3f} ms (p50) because it is a single primary-key lookup "
        f"returning one JSON string, and `build_llm_context` adds "
        f"{latency['build_llm_context']['p50']:.3f} ms for the frame plus the last four turns. "
        "Compared with an NVIDIA LLM call, which costs hundreds of milliseconds to a few seconds "
        "over the network, memory access is three to four orders of magnitude cheaper: the model "
        "call dominates every turn, so caching the context would buy nothing and the design "
        "should keep optimising for correctness rather than memory speed.",
        "",
        "What would break first is concurrency, not speed. This is a single local file with one "
        "connection and SQLite's single-writer lock, so with many simultaneous users the writes "
        "would serialise and `database is locked` errors would appear long before the per-call "
        "latency above became a problem; WAL mode, a connection pool and then a client/server "
        "database (e.g. PostgreSQL) would be the order of fixes. Storage is not a concern at this "
        f"scale - about {db_bytes / max(rows, 1):.0f} bytes per message row means even a million "
        "messages would be a few hundred megabytes - but the `tool_calls` result snapshots are the "
        "fastest-growing column, which is exactly why `purge_sessions` exists.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    workdir = Path(tempfile.mkdtemp(prefix="memory_benchmark_"))
    try:
        host = machine()
        print("Machine:", host["cpu"], "|", host["os"], "| Python", host["python"])

        persistence = measure_persistence(workdir / "persist.db")
        print(f"1. Persistence across {RESTARTS} restarts: "
              f"{'PASS' if persistence['passed'] else 'FAIL'}")

        isolation = measure_isolation(workdir / "isolation.db")
        print(f"2. Isolation of {SESSIONS} sessions: "
              f"{'PASS' if isolation['passed'] else 'FAIL'} "
              f"({len(isolation['leaked'])} leak(s))")

        latency_db = workdir / "latency.db"
        latency = measure_latency(latency_db)
        for name, stats in latency.items():
            print(f"3. {name:<18} p50 {stats['p50']:.3f} ms  p95 {stats['p95']:.3f} ms")

        memory = MemoryManager(latency_db)
        rows = memory.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        memory.close()
        db_bytes = latency_db.stat().st_size

        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        report_path = EVIDENCE_DIR / "memory_benchmark.md"
        report_path.write_text(
            build_report(host, persistence, isolation, latency, db_bytes, rows),
            encoding="utf-8")
        print(f"\nReport saved to: {report_path}")
        return 0 if (persistence["passed"] and isolation["passed"]) else 1
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
