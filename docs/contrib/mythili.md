# Individual contribution - Nishtala Mythili (2025AB05082)

- **Module owned:** persistent memory (L5) - `database/database.py`, `src/memory_manager.py`
- **Change:** `mythili-memory-inspection` (OpenSpec) · **Branch:** `mythili/memory-inspection`
- **Tests owned:** `tests/test_memory.py`, `tests/test_inspect_memory.py`,
  `tests/test_llm_memory.py`, UC5 in `tests/test_conversation.py`

> **Before submission:** fill in the video timestamp, read the AI-use declaration in
> section 5, and sign it. Do not submit a timestamp or a claim that is not true.

## 1. Report paragraph

Memory is what separates this assistant from a stateless question-answering script, so my
work is the layer that makes the conversation survive both the next turn and the next
process. The journey frame (source, destination, time, time type, mode, optimisation, the
slot currently being asked for, and a compact summary of the last results) is stored as
JSON in the `journey_state` table, one row per session, and every journey the user was
actually shown is snapshotted into `journey_history`; messages and tool calls go to
`messages` and `tool_calls`. Because none of that lives in a Python variable, re-opening
the same session id after a restart continues the trip exactly where it stopped, which is
test case T05 and `test_state_survives_restart`. In this change I added the operational
half of that story: `list_sessions`, `session_summary`, `export_session` and
`purge_sessions` on the memory manager, a `scripts/inspect_memory.py` CLI that prints the
stored state, message history, journey history, tool calls and LLM calls as Markdown, and
`scripts/memory_benchmark.py`, which measures rather than asserts that the memory works.
For the mandatory LLM slice I added `build_llm_context`, which turns the stored frame plus
the last four turns into the context dictionary the LLM parser reads - using stop *names*
and a readable clock, because that text goes to a language model - and an `llm_calls`
audit table with `log_llm_call`, recording model, success, latency and whether the
rule-based fallback had to be used, but deliberately never the API key or the prompt.
The benchmark shows SQLite is far faster than this assistant needs (`get_state` p50
0.008 ms, the slowest operation `add_message` p95 0.375 ms on an Apple M1 Pro), so memory
costs well under a millisecond per turn against the hundreds of milliseconds an NVIDIA LLM
call takes; what would break first with many users is not speed but SQLite's single-writer
lock. Once Ramesh's parser was merged I added two tests across the seam between us, so the
context I build is proven to drive `src/llm_nlu.parse` and the `NLUResult` it returns is
proven to fit `log_llm_call` - the wiring itself stays Likhith's.

## 2. Technical challenges resolved (my own words)

**a) The delta spec and the shared LLM contract disagreed, and I had to pick one.**
My spec scenario says that for a session with no messages "every state slot is null", but
the context shape documented in `src/llm_types.py` - the contract Keshav and Ramesh build
against - lists `time_type` as `"depart" | "arrive"`, `mode` as `"bus" | "metro" | "any"`
and `optimise` as `"fastest" | "cheapest" | "fewest_transfers"`, with no `None` option.
Only `source`, `destination`, `time` and `awaiting` are nullable there. If I had followed
my own scenario literally, Ramesh's parser would have received `None` for three fields it
is typed to never receive, and the bug would have surfaced in his module, not mine. I kept
the shared contract authoritative: the four nullable slots come back as `None` for an
unknown session, and the three non-nullable ones keep their documented defaults. The
decision is written into the `build_llm_context` docstring and asserted both ways in
`test_context_empty_session_is_blank`, so the next person reading the test sees the
reasoning instead of rediscovering the conflict.

**b) `session_summary` was about to create the session it was asked to describe.**
`get_state` auto-creates a missing session - which is right for the conversation path,
because the first turn of a new chat should just work. But `session_summary` calls
`get_state` to report the current frame, so inspecting a session id that does not exist
would have silently written a `sessions` row and an empty `journey_state` row. An
inspector that modifies what it inspects is worse than useless for a viva demo: listing
sessions after a typo would show a session that only exists because I looked for it.
I made `session_summary` check the `sessions` table first and return `None` before
reaching `get_state`, and wrote `test_session_summary_unknown_session_creates_nothing` to
assert both tables are still empty afterwards.

**c) An argument-order bug in my own CLI, caught by my own test.**
`inspect_memory.py --export out.json`, with no `--session`, printed the help text and
returned 1 instead of explaining that `--export` needs a session. I had put the
"nothing to do" check before the `--export` validation, so the useful error was
unreachable. `test_export_without_session_is_rejected` failed on the exit code, which is
exactly why I asserted the code and not just the output.

## 3. Commit IDs on `mythili/memory-inspection`

- `d62b8b3` — Add session management, memory inspector, LLM context and benchmark
  (`src/memory_manager.py`, `database/database.py`, `scripts/inspect_memory.py`,
  `scripts/memory_benchmark.py`, the three test files, both evidence reports, the
  cross-module review and this document)
- `27e4679` — Add a session picker to the Streamlit sidebar (`app.py`, `tests/test_ui.py`;
  outside this change's declared scope, kept separate so it can be dropped on its own)

Raised as PR #4 (`mythili/memory-inspection` → `main`), branched from `main` @ `49bbc42`
after the NLU merge (#2).

## 4. Viva questions on my new code

These are in addition to Q17-Q20 in `docs/viva_questions.md`, which cover the base memory
design (what is stored and where, why a frame beats replaying the last message, what
`reset_state` does, and how the UI resumes a session from the URL).

Numbering: `docs/viva_questions.md` ends at Q24 and Ramesh has already taken Q25-Q27 for
his new questions in `docs/contrib/ramesh.md`, so mine continue from Q28. If Keshav or
Likhith also start at Q25 we should renumber once, centrally.

**Q28. Why does `build_llm_context` send stop names instead of the stop ids you store?**
Because the consumer is a language model reading English, not a lookup table. `MAJ` is
meaningless to it, "Majestic" is not, and the model's own output is matched back to ids by
Ramesh's parser. For the same reason `time_min` (540) is formatted as "9:00 AM". The
mapping is injected - `MemoryManager(db, stop_names=...)` or a per-call override - so the
memory layer never imports the transport data layer and `tests/test_llm_memory.py` can run
with a three-entry dictionary instead of the CSVs.

**Q29. How does adding `llm_calls` not break a database created last week?**
Every statement in `SCHEMA` is `CREATE TABLE/INDEX IF NOT EXISTS`, and `get_connection`
replays the whole script on every open. An old file therefore gains the new table and
keeps every existing row; no `ALTER TABLE` and no migration script is needed.
`test_database_created_before_this_change_still_opens` proves it by building a database
with the pre-change schema by hand, opening it with the new `MemoryManager`, and checking
that the old journey state is still readable and the new table now works.

**Q30. Why is `purge_sessions` a single transaction, and what does the `--yes` flag protect?**
Six tables hold per-session rows. Deleting them one autocommit at a time means an
interruption could leave messages or tool calls pointing at a session that no longer
exists. `with self.conn:` makes all six deletes commit or roll back together, so memory is
never left half-deleted. `--yes` protects against the fact that purging cannot be undone:
without it the CLI lists exactly which sessions match the cutoff and deletes nothing, and
`test_purge_without_yes_is_a_dry_run` asserts both sessions still exist after a dry run.

**Q31. Your benchmark says memory is sub-millisecond. So what?**
It tells us where *not* to optimise. A turn does a handful of memory calls costing well
under a millisecond, while one NVIDIA LLM call costs hundreds of milliseconds to seconds -
three to four orders of magnitude more - so caching the context would buy nothing
measurable. The honest limit is concurrency, not latency: one local file, one connection
and SQLite's single-writer lock, so many simultaneous users would hit "database is locked"
long before these numbers mattered. The fix order would be WAL mode, then a connection
pool, then a client/server database.

## 5. Individual AI-use declaration

- **Tool used:** Claude (Claude Code CLI), the same assistant disclosed in report section
  10 and `CONTRIBUTIONS.md`.
- **Purpose:** implementing this change - the session-management functions, the inspector
  CLI, the benchmark script, the LLM context and call log, the tests for all of them, the
  cross-module review in `docs/reviews/mythili_review.md`, and the drafting of this
  document.
- **My files that were AI-assisted:** `database/database.py` (the `llm_calls` table),
  `src/memory_manager.py` (session management + LLM slice), `scripts/inspect_memory.py`,
  `scripts/memory_benchmark.py`, `tests/test_memory.py`, `tests/test_inspect_memory.py`,
  `tests/test_llm_memory.py`, `evidence/memory_inspection.md`,
  `evidence/memory_benchmark.md`, `docs/reviews/mythili_review.md`, this file.
- **What I changed / verified myself:** _to be completed by me before submission - state
  honestly what you reviewed, re-ran and altered, and do not claim more than that._
- **How it was tested:** `python -m pytest -q` -> 118 passed (81 before this change, i.e.
  on top of Ramesh's merged NLU work). My three test files hold 42 tests, 37 of them new.
  `python scripts/run_evidence.py` -> T01-T10 all PASS. `python scripts/inspect_memory.py`
  run against both the evidence database and the live application database.
  `python scripts/memory_benchmark.py` -> persistence PASS, isolation PASS, latency
  recorded in `evidence/memory_benchmark.md`. Memory persistence was also confirmed by
  hand: `python cli.py --session mythili-demo`, quit the process, start it again and ask
  "what was my last journey?" - the journey comes back from SQLite. After rebasing onto
  the merged `ramesh/nlu-evaluation` work I re-ran the whole suite and the evidence script,
  and added two seam tests that feed `build_llm_context` into his `src/llm_nlu.parse` and
  his `NLUResult` back into `log_llm_call`.
- **Signature / date:** _______________________

## 6. Video segment (~3 min)

1. The schema: six tables, and why `journey_state` is working memory while
   `journey_history` is episodic (30 s).
2. `python scripts/inspect_memory.py --session <id>` live, pointing at the stored frame,
   the journey history and the `llm_calls` table (60 s).
3. Streamlit: plan a journey, restart the server, reload the same `?session=` URL, ask
   "what was my last journey?" (60 s).
4. `python -m pytest tests/test_memory.py tests/test_llm_memory.py
   tests/test_inspect_memory.py -q` and the benchmark report (30 s).

- Video timestamp: _pending_
