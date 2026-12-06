# Microsoft Stream demo plan (target ≈ 16 min; allowed 12–20)

**Setup before recording:** project outside OneDrive, `.env` with `TRANSPORT_DEMO_NOW=08:00`, venv active,
terminal + VS Code + browser ready, font zoomed to 125 %. Delete `database\conversation_memory.db` for a clean start.
Each member is on camera or clearly announces their name before speaking.
Note the real start/end times of every segment for the contribution matrix.

| Time | Presenter | What to show | Key points to say |
|---|---|---|---|
| 0:00–1:30 | Likhith | Title slide/README | Group 87, four names + IDs, P38 calculation (21037 mod 50 = 37 → P38), problem, L4 + L5 selected |
| 1:30–4:00 | Likhith | `docs/architecture.md` diagrams; `conversation_manager.py`, `tool_registry.py`, `dialogue_manager.handle` | Per-turn pipeline; where state is read/written; tool spec + schema check + audit log; rule-based by choice (no paid API) |
| 4:00–6:30 | Likhith | `streamlit run app.py`; UC1 and **UC3** (4 turns) | Point to the sidebar: trip context updates, tool calls with latency. Turn 4 keeps source + time |
| 6:30–9:00 | Keshav | `generate_dataset.py`, CSVs, `route_service.find_routes`, `schedule_service.find_trips`; run `pytest tests/test_routes.py tests/test_schedules.py -v` | Synthetic GTFS-lite; direct + 1-transfer search; 5-min connection rule; arrive-by logic; own challenge |
| 9:00–11:30 | Mythili | `database.py` schema, `memory_manager.py`; DB Browser/`sqlite3` showing `journey_state` + `tool_calls`; **UC5**: stop Streamlit, restart, reopen same URL, "what was my last journey?"; `pytest tests/test_memory.py -v` | Working vs episodic memory; merge/rollback rules; persistence across restart; own challenge |
| 11:30–14:30 | Ramesh | `validators.py`, `entity_extractor.py`, `intent_classifier.py`; negative tests live: "from Mars…", "Majestic to Majestic", "at 25:70", "11:30 pm"; run `python scripts\run_evidence.py` and open `evidence/test_results.md` | Validation before tools; nothing invalid is stored; T01–T10 results; intent-accuracy experiment; own challenge |
| 14:30–15:30 | Likhith | UC4 (metro only, cheapest, alternatives), full `pytest -q` | Comparison tool; all tests pass |
| 15:30–16:30 | All (≈15 s each) | README limitations section | Each states one limitation + the Phase II plan (live disruptions, route optimisation, plan only) |

Check after uploading: the Stream link opens for faculty, permissions are set, and the timestamps are copied into `CONTRIBUTIONS.md` and the report.
