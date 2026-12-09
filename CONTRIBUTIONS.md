# Contribution matrix (Group 87 · P38)

> **Status: DRAFT.** The initial implementation was produced with an AI coding assistant (disclosed in report §10).
> Before submission, each member must: (1) read and run their own modules and tests, (2) make their own
> changes and commits under their own Git identity, (3) write their cross-module review, and (4) fill in the
> commit IDs and video timestamps below. Do **not** fill in commit IDs, timestamps or challenges that did not happen.

| Member | Reg. No. | Technical responsibility | Source files / functions | Tests owned | Cross-module review (Appendix A) | Technical challenge resolved | Commit IDs | Video timestamp |
|---|---|---|---|---|---|---|---|---|
| Keshav Kumar Kashyap | 2025AA05007 | Synthetic dataset, route lookup, schedule lookup | `data/generate_dataset.py`; `src/route_service.py` (`TransportData`, `RouteService.find_routes`, `_segment`, `compare_routes`, `resolve_stop`); `src/schedule_service.py` (`find_trips`, `_timed`, `next_departure_at`) | `tests/test_routes.py`, `tests/test_schedules.py` | Review `src/validators.py` → `docs/reviews/keshav_review.md` | Candidate: "arrive-by" ranking initially chose the earliest arrival, so a 3:25 PM departure was preferred to 4:50 PM for "arrive by 6 pm"; fixed with a time-type-aware key in `compare_routes` | _pending_ | _pending_ |
| Likhith B A (coordinator) | 2025AA05017 | Architecture, orchestration, tool calling (L4), dialogue/decision logic, response generation, UI | `src/conversation_manager.py`; `src/tool_registry.py`; `src/dialogue_manager.py` (`handle`, `_search`); `src/response_generator.py`; `app.py`; `cli.py`; `docs/architecture.md` | `tests/test_conversation.py` (UC1, UC3, tool failure), `tests/test_ui.py` | Review `src/memory_manager.py` → `docs/reviews/likhith_review.md` | Candidate: "Majestic to Majestic" partly updated the frame (source changed, destination rolled back) and still searched; fixed by rejecting both values when they are equal in one message | _pending_ | _pending_ |
| Nishtala Mythili | 2025AB05082 | Persistent memory (L5), SQLite schema, context update rules | `database/database.py`; `src/memory_manager.py` (`get_state`, `save_state`, `reset_state`, `add_journey`, `log_tool_call`); `DialogueManager._merge` (slot merge/rollback) | `tests/test_memory.py` (incl. restart test), UC5 in `tests/test_conversation.py` | Review `src/route_service.py` + `src/schedule_service.py` → `docs/reviews/mythili_review.md` | Candidate: the UI test wrote into the real `conversation_memory.db`; fixed with the `JOURNEY_DB_PATH` override so tests use a temporary DB | _pending_ | _pending_ |
| Ramesh Chaudhary | 2025AA05931 | Input validation, NLU (intent + entities), testing and evaluation | `src/validators.py`; `src/entity_extractor.py`; `src/intent_classifier.py`; `scripts/run_evidence.py`; `evidence/test_results.md` | `tests/test_validation.py`, negative tests in `tests/test_conversation.py`, T01–T10 evidence run | Review `src/dialogue_manager.py` → `docs/reviews/ramesh_review.md` | Candidate: the mode regex matched the bare word "any", so "is there any bus" set mode=any; narrowed to explicit phrases ("any mode", "bus or metro") | _pending_ | _pending_ |

"Candidate" challenges are real issues found and fixed during the first build (see `DEVLOG.md`). Each member should
reproduce theirs (e.g. by temporarily reverting the fix and running the test), explain it in their own words, or
replace it with a challenge they personally solve while extending their module.

## Review artifact template (`docs/reviews/<name>_review.md`)
```
Reviewer: <name>   Module reviewed: <file>   Date:
1. What the module does (own words)
2. Inputs/outputs checked
3. Issues found (bug / readability / missing test) - with line refs
4. Tests I ran and results
5. Suggested or applied changes (commit id)
```

## Individual AI-use declaration (each member)
Tool(s) used, purpose, which of my files were AI-assisted, what I changed, how I tested it. Signature/date.
