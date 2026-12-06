## Context
`MemoryManager` wraps one `sqlite3` connection; tables are `sessions`, `messages`, `journey_state`,
`journey_history` and `tool_calls`. Tests use `tmp_path` databases.

## Decisions
- `session_summary(sid)` returns `{session_id, created_at, last_active, turns, journeys, tool_calls,
  tool_errors, current_state}` using SQL `COUNT` queries, not Python loops.
- `export_session(sid)` returns plain dicts (JSON-serialisable) for all five tables, ordered by time.
- `purge_sessions(older_than_days)` deletes in one transaction from all five tables for sessions whose
  `last_active` is older than the cutoff; returns the number of sessions removed. The CLI requires `--yes`.
- Inspector output is Markdown so it can be pasted straight into `evidence/memory_inspection.md` and shown on video.
- Benchmark measures with `time.perf_counter` over 1000 iterations and reports p50/p95 for `get_state`,
  `save_state`, `add_message`; persistence is checked across 3 sequential `MemoryManager` restarts;
  isolation across 20 interleaved sessions. It runs on a temporary DB, never the real one.

## LLM slice B: context + call log (mandatory)
- `build_llm_context(sid, max_turns=4)` returns exactly the dict shape documented in `src/llm_types.py`: stop **names**
  (not ids, because the model reads names), time formatted like `9:00 AM`, and the last `max_turns` messages (user and
  assistant, oldest first, each truncated to 300 chars). An unknown session returns an empty state and no turns.
- `llm_calls(id, session_id, turn, model, ok, latency_ms, used_fallback, error, ts)` created with
  `CREATE TABLE IF NOT EXISTS`, so old DB files keep working. Never store the API key or the full prompt.
- `log_llm_call(sid, turn, model, ok, latency_ms, used_fallback, error)`.
- The inspector and `session_summary` add `llm_calls`, `llm_fallbacks` and median LLM latency. `export_session` and `purge_sessions` include `llm_calls`.
- Stop names come from `TransportData.stop_names`: pass the mapping into `build_llm_context` (or the `MemoryManager`
  constructor) rather than reading CSVs inside the memory layer.

## Risks / Trade-offs
- Purge is destructive → tested only on temporary DBs; CLI dry-run by default.
- Latency numbers vary by laptop → report the machine (CPU, OS) with the numbers; don't claim more than you measured.
