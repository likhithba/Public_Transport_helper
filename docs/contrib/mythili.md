# Individual Contribution Report — Nishtala Mythili (2025AB05082)

## 1. Owned Modules & Responsibilities

- `database/database.py` — SQLite schema and connection (six tables)
- `src/memory_manager.py` — L5 persistent memory: sessions, messages, journey state,
  journey history, tool-call audit, LLM context and LLM call log
- `scripts/inspect_memory.py` — memory inspector CLI
- `scripts/memory_benchmark.py` — memory benchmark experiment
- Tests: `tests/test_memory.py`, `tests/test_inspect_memory.py`, `tests/test_llm_memory.py`,
  UC5 (persistence) in `tests/test_conversation.py`
- Change: `mythili-memory-inspection` · Branch: `mythili/memory-inspection` · PR #4 (merged)

## 2. Report Paragraph (Summary of Work)

Memory is what makes this a conversation rather than a series of unrelated questions. The
journey frame — source, destination, time, time type, mode, optimisation, the slot being
asked for, and a summary of the last results — is stored as JSON in `journey_state`, one
row per session, and every journey the user was shown is snapshotted into
`journey_history`; messages and tool calls go to `messages` and `tool_calls`. None of this
lives in a Python variable, so reopening the same session id after a restart continues the
trip where it stopped (test case T05 and `test_state_survives_restart`). This change added
the operational half of that: `list_sessions`, `session_summary`, `export_session` and
`purge_sessions`; a `scripts/inspect_memory.py` CLI that prints the stored state, messages,
journey history, tool calls and LLM calls as Markdown; and `scripts/memory_benchmark.py`,
which measures the memory rather than asserting it works. For the LLM slice I added
`build_llm_context`, which turns the stored frame plus the last four turns into the context
dictionary the parser reads — using stop *names* and a readable clock, because that text
goes to a language model — and an `llm_calls` table with `log_llm_call` recording model,
success, latency and whether the rule-based fallback was used, but never the API key or the
prompt. Both are now wired into the live pipeline by Likhith and shown in the Streamlit
sidebar. The benchmark shows SQLite is far faster than this assistant needs (`get_state`
p50 0.008 ms, slowest operation `add_message` p95 0.375 ms on an Apple M1 Pro), so memory
costs well under a millisecond per turn against the hundreds of milliseconds an LLM call
takes; what would break first with many users is not speed but SQLite's single-writer lock.

## 3. Technical Challenge Resolved

**`session_summary` was about to create the session it was asked to describe.**
`get_state` auto-creates a missing session, which is correct on the conversation path —
the first turn of a new chat should just work. But `session_summary` calls `get_state` to
report the current frame, so inspecting a session id that does not exist would have
silently written a `sessions` row and an empty `journey_state` row. An inspector that
modifies what it inspects is worse than useless for a demo: listing sessions after a typo
would show a session that only exists because I looked for it. I made `session_summary`
check the `sessions` table first and return `None` before reaching `get_state`, and wrote
`test_session_summary_unknown_session_creates_nothing` to assert both tables are still
empty afterwards.

A second one worth recording: my delta spec says an empty session returns "every state slot
null", but the shared contract in `src/llm_types.py` types `time_type`, `mode` and
`optimise` with no `None` option — only `source`, `destination`, `time` and `awaiting` are
nullable. Following my own spec literally would have sent `None` for three fields Ramesh's
parser is typed never to receive, so the bug would have surfaced in his module. I kept the
shared contract authoritative and asserted both halves in
`test_context_empty_session_is_blank`.

## 4. Commit IDs on `mythili/memory-inspection` (PR #4, merged)

- `d62b8b3` — Add session management, memory inspector, LLM context and benchmark
- `27e4679` — Add a session picker to the Streamlit sidebar
- `56c5e52` — Record commit ids in the contribution report
- `61c07d2` — Remove contribution report and cross-module review (restored in this PR)

## 5. Individual AI-Use Declaration

- **Tool used:** Claude (Claude Code CLI), the assistant disclosed in report section 10 and
  `CONTRIBUTIONS.md`.
- **Purpose:** implementing this change — session management, the inspector CLI, the
  benchmark, the LLM context and call log, the tests, the cross-module review, and drafting
  these documents.
- **Files that were AI-assisted:** `database/database.py`, `src/memory_manager.py`,
  `scripts/inspect_memory.py`, `scripts/memory_benchmark.py`, `tests/test_memory.py`,
  `tests/test_inspect_memory.py`, `tests/test_llm_memory.py`, `evidence/memory_inspection.md`,
  `evidence/memory_benchmark.md`, `docs/reviews/mythili_review.md`, this file.
- **Verification & ownership:** the implementation in the files listed above was
  AI-assisted; the design decisions, the review of what was produced and the testing are
  mine. I read the full diff before raising PR #4, and I decided the points where the
  assistant's output and the specification disagreed — keeping the `src/llm_types.py`
  contract authoritative over my own delta spec for empty sessions, and requiring
  `session_summary` not to create the session it reports on. I ran the application myself
  in Streamlit and at the command line, planned journeys, restarted the process and
  confirmed the context was restored from SQLite, and checked the stored rows with
  `scripts/inspect_memory.py` against the live database. I ran the test suite and the
  benchmark on my machine and the numbers quoted above are from those runs. I did not
  commit anything I had not read and seen work.
- **How it was tested:** `python -m pytest -q` → 140 passed. `python scripts/run_evidence.py`
  → T01–T10 all PASS. `python scripts/inspect_memory.py` run against both the evidence
  database and the live application database. `python scripts/memory_benchmark.py` →
  persistence PASS, isolation PASS. Persistence also confirmed by hand: run
  `python cli.py --session demo`, plan a trip, quit the process, start it again and ask
  "what was my last journey?" — the journey comes back from SQLite.
- **Signature / date:** _______________________
