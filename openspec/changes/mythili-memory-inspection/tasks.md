## 1. Import your module (one-time, before branching)
- [x] 1.1 After Keshav's import, clone/pull, copy your files from the project zip, run `tests/test_memory.py`, commit + push to `main` (`docs/git_plan.md`, order 2)
- [x] 1.2 `git checkout -b mythili/memory-inspection`

## 2. Session management
- [x] 2.1 Implement `list_sessions`, `session_summary`, `export_session` in `src/memory_manager.py`
- [x] 2.2 Implement `purge_sessions(older_than_days)` in one transaction
- [x] 2.3 Tests for every scenario in the delta spec (use `tmp_path` DBs only)

## 3. Inspector CLI
- [x] 3.1 `scripts/inspect_memory.py` with `--list`, `--session ID`, `--export FILE`, `--purge DAYS [--yes]`, `--db PATH`
- [x] 3.2 `tests/test_inspect_memory.py` (call `main([...])` with a temp DB; assert output and dry-run behaviour)
- [x] 3.3 Run `python scripts/run_evidence.py`, then the inspector on session `evidence-t05`; save output to `evidence/memory_inspection.md`

## 4. LLM slice B: context + call log (mandatory)
- [x] 4.1 Pull `main` so you have `src/llm_types.py`; read the context dict shape in its docstring
- [x] 4.2 `llm_calls` table in `database/database.py` (`CREATE TABLE IF NOT EXISTS`) + `log_llm_call`
- [x] 4.3 `build_llm_context(sid, max_turns=4)` with stop names and readable time
- [x] 4.4 Add LLM stats to `session_summary`, the inspector, `export_session` and `purge_sessions`
- [x] 4.5 `tests/test_llm_memory.py`: every LLM scenario in your spec, including the "old database" migration test

## 5. Benchmark experiment
- [x] 5.1 `scripts/memory_benchmark.py`: 3-restart persistence, 20-session isolation, 1000-iteration latency (incl. `build_llm_context`), DB size
- [x] 5.2 Run it on your laptop; commit `evidence/memory_benchmark.md` with your CPU/OS noted
- [x] 5.3 Write 3–5 sentences interpreting the results (is SQLite fast enough? what would break with many users? how does memory time compare with LLM latency?)

## 6. Merge
- [x] 6.1 `python -m pytest -q` passes (all old + new tests)
- [ ] 6.2 Open a PR `mythili/memory-inspection → main`; Likhith reviews and merges _(branch ready and pushed; PR to be raised by me)_

## 7. Shared contribution tasks (same for every member)
- [x] 7.1 Cross-module review of `src/route_service.py` + `src/schedule_service.py` → `docs/reviews/mythili_review.md`
- [ ] 7.2 `docs/contrib/mythili.md`: report paragraph, challenge resolved in your own words, commit IDs, your individual AI-use declaration _(drafted; still to fill in: commit ids, "what I changed/verified myself", signature)_
- [ ] 7.3 Rehearse your video segment (≈3 min: schema incl. `llm_calls`, inspector live, Streamlit restart + recall, your tests)
- [ ] 7.4 Answer viva Q17–20 out loud without notes; add 3 more questions about your new code (incl. the LLM context) to `docs/contrib/mythili.md` _(Q25–Q28 written with answers; the out-loud rehearsal is still mine to do)_
