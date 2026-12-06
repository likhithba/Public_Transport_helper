## Why
L5 memory is the project's headline capability, but today the only way to see it is the Streamlit sidebar.
Mythili owns memory, so this change adds session management functions, a memory inspector CLI that shows exactly
what is stored (ideal for the video and viva), and a measured memory benchmark as the experimental artifact.

**Owner:** Nishtala Mythili (2025AB05082) · **Branch:** `mythili/memory-inspection` · **Effort:** ~13 h (9 h memory + 4 h mandatory LLM slice)

## What Changes
- `MemoryManager.list_sessions()`, `session_summary(sid)`, `export_session(sid)`, `purge_sessions(older_than_days)`.
- New CLI **`scripts/inspect_memory.py`**: list sessions; show one session's state, messages, journeys and tool
  calls; export to JSON; purge old sessions (only with `--yes`).
- New script **`scripts/memory_benchmark.py`**: restart persistence, session isolation and latency/size measurements
  → `evidence/memory_benchmark.md`.
- **LLM slice B (mandatory):** `build_llm_context(sid)` turns the stored journey frame + last 4 turns into the
  context the LLM parser reads; new `llm_calls` table + `log_llm_call(...)`; LLM statistics (calls, fallback rate,
  median latency) in the inspector and the benchmark. Contract: `src/llm_types.py`.

## Files this change may touch
`database/database.py`, `src/memory_manager.py`, `scripts/inspect_memory.py`, `scripts/memory_benchmark.py`,
`tests/test_memory.py`, `tests/test_inspect_memory.py`, `tests/test_llm_memory.py`, `evidence/memory_inspection.md`,
`evidence/memory_benchmark.md`, `docs/contrib/mythili.md`, `docs/reviews/mythili_review.md`.

## Out of scope
Calling the LLM (Keshav), parsing its output (Ramesh), wiring (Likhith), UI changes (`app.py`), multi-user authentication, encryption, changes to the slot merge rules in `dialogue_manager.py`.

## Capabilities
### Modified Capabilities
- `conversation-memory`: session management, inspection/export, purge, measured benchmark, LLM context and LLM call log.

## Impact
No schema-breaking changes: new columns or tables need `CREATE ... IF NOT EXISTS` so old DB files keep working.
