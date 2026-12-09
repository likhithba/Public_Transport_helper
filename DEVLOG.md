# Development log

## 2026-11-30: Stage 1–6 initial build (with help of an AI assistant)
* Read the assignment brief (docx). Confirmed P38 = ((5007+5017+5082+5931) mod 50) + 1 = 38.
  L-mapping from brief: L1–L3 core, L4 tools, L5 memory, L6 semantic retrieval, L7–L8 grounded RAG. Selected L4 + L5.
* Environment check: Python 3.10.12, git 2.34, pandas 2.3.3 available; installed streamlit 1.65 and pytest 9.2.
* Built the synthetic dataset generator (18 stops, 9 routes × 2 directions, 1146 trips) and smoke-tested route/schedule search.
* Built NLU, validators, SQLite memory, tool registry, dialogue manager, response generator, Streamlit UI, CLI.
* First scripted conversation run found 3 issues, all fixed and retested:
  1. "Majestic to Majestic" partly changed the frame and still searched → reject both values (dialogue_manager).
  2. Arrive-by "fastest" preferred early departures → time-type-aware ranking (route_service.compare_routes).
  3. "at 2 am" silently returned 5 AM trips → added a "first available departure is at …" note.
* Found during review: the mode regex matched bare "any" ("any bus" → mode any) → narrowed the pattern.
* Replaced the python-dotenv dependency with a 15-line loader (`src/config.py`).
* The UI test was writing into the real DB → added the `JOURNEY_DB_PATH` override.
* Pytest: 51 passed. `scripts/run_evidence.py`: T01–T10 10/10 PASS (demo clock 08:00).
* Measured latency: find_routes ≈ 0.35 ms, find_trips ≈ 0.3 ms, full search turn ≈ 8 ms.
* Mermaid diagrams rendered to PNG with mermaid-cli (docs/diagrams/).

## Next
* Members review/own modules, write review artifacts, commit under own identities.
* Capture Streamlit screenshots on Windows; write report PDF; record video.

## 2026-11-30: Stage 7–10 (with help of an AI assistant)
* Coordinator ran the app on Windows 11: pytest 51 passed; Streamlit UC1 output matched the expected timetable values.
* Captured 10 UI screenshots from the real app (Playwright + headless Chrome). Real server restart test:
  killed Streamlit, restarted, reopened ?session=shot-uc3 → previous journey recalled from SQLite.
* On the Windows-mounted folder the evidence run hit `sqlite3 disk I/O error` (sandbox cannot delete SQLite's
  journal file) → added EVIDENCE_DB_PATH override; README advises keeping the repo outside OneDrive.
* Added docs/git_plan.md, docs/demo_script.md, docs/viva_questions.md (24 Q&A).
* Report draft built from report_src.md + real evidence via report/build_report.py (pandoc + Chrome) → 13-page PDF.
