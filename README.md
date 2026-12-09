# Public Transport Journey Helper (P38)

**BITS Pilani WILP · Conversational AI (S1-26_AIMLCZG521) · Assignment 1, Phase I · Group 87**

A conversational assistant that plans bus and metro journeys in natural language. It captures the
source, destination, departure or arrival time and travel preferences across several turns, calls
**mock route and schedule functions** (L4), and keeps the trip context in **persistent SQLite memory** (L5),
so follow-up questions work without repeating details. The memory also survives an app restart.

> ⚠️ All stops, routes, timings and fares are **simulated demonstration data** loosely named after
> Bengaluru localities. They are **not** official BMTC / Namma Metro information. There is no live data.

## Team

| Member | Reg. No. | Ownership |
|---|---|---|
| Keshav Kumar Kashyap | 2025AA05007 | Dataset, route service, schedule service |
| Likhith B A (coordinator) | 2025AA05017 | Architecture, orchestration, tool registry, dialogue manager, response generation, UI |
| Nishtala Mythili | 2025AB05082 | SQLite persistence, memory manager, context updates |
| Ramesh Chaudhary | 2025AA05931 | Validators, intent classifier, entity extractor, testing and evaluation |

Project allocation: P = ((5007 + 5017 + 5082 + 5931) mod 50) + 1 = (21037 mod 50) + 1 = 37 + 1 = **P38**.

## Architecture (summary)

```
User → Streamlit UI / CLI → ConversationManager
        → validate input → EntityExtractor + IntentClassifier
        → DialogueManager  (reads journey_state from SQLite)
             → missing slot?  → clarification question
             → complete?      → ToolRegistry: validate_* → find_routes → find_trips → compare_routes
        → ResponseGenerator (templates + tool output only) → output validation
        → MemoryManager (writes messages, journey_state, journey_history, tool_calls)
```
Full diagrams: [`docs/architecture.md`](docs/architecture.md). Design details: [`docs/technical_design.md`](docs/technical_design.md).

## Prerequisites

* Python 3.10+ (developed on 3.11 / Windows 11, also tested on 3.10 and 3.13)
* No API keys, no GPU, no internet access needed at runtime

## Setup (Windows PowerShell)

```powershell
cd Group_87_P38_Public_Transport_Helper
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
copy .env.example .env                # optional: fixes the demo clock at 08:00
python data\generate_dataset.py       # (re)creates the synthetic CSVs (already committed)
```
macOS/Linux: use `source .venv/bin/activate` and `/` paths.

## Run

```powershell
streamlit run app.py                  # web chat UI → http://localhost:8501
python cli.py --session demo          # interactive terminal chat
python -m pytest -q                   # unit + end-to-end tests
python scripts\run_evidence.py        # executes T01–T10, writes evidence/ (transcripts, results, tool log)
python scripts\run_evidence.py --nlu llm   # same tests with the NVIDIA LLM parser → evidence/llm/
```

## Optional: NVIDIA LLM parser (`NLU_MODE=llm`)

By default the app uses the rule-based parser and needs **no API key**. To let an open model served from NVIDIA's
OpenAI-compatible endpoint interpret messages instead:

1. Create a free API key at build.nvidia.com (it starts with `nvapi-`).
2. In your `.env` (never commit it):
   ```
   NLU_MODE=llm
   NVIDIA_API_KEY=nvapi-...
   NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
   NVIDIA_MODEL=<model id agreed by the team>
   LLM_TIMEOUT_S=15
   ```
3. Run `streamlit run app.py`. The sidebar shows which parser answered each turn.

The model only turns the message into JSON (intent, stops, time, preferences). Every value is re-validated against the
stop list and validators, and routes, times and fares still come only from the tools, so the model cannot invent
transport data. If there is no key, a timeout, invalid JSON or an unknown intent, the turn falls back to the rules and
the reason is logged in the `llm_calls` table.
The UI keeps the session ID in the URL (`?session=...`). Reload the page or restart Streamlit with
the same URL, and the conversation continues from SQLite.

## Example conversation (expected input/output)

| Turn | User | Assistant behaviour |
|---|---|---|
| 1 | I want to travel from Majestic to Electronic City | Stores source and destination, asks for the time |
| 2 | Show me the next available bus | Uses "now" (demo clock), sets mode=bus, calls `find_routes` → `find_trips` |
| 3 | What if I leave at 9 AM? | Changes only the time and re-runs the schedule and comparison |
| 4 | Change the destination to Whitefield | Keeps source=Majestic and time=9 AM, new destination, new route search |
| 5 | What was my last journey? | Reads `journey_history` from SQLite |

Other supported requests: `arrive by 6 pm`, `metro only`, `cheapest` / `fastest` / `fewest transfers`,
`show alternatives`, `start a new journey`, `help` (lists stops).

## Project structure

```
app.py                 Streamlit UI          cli.py              CLI + transcript recorder
src/
  conversation_manager.py   orchestrator (per-turn pipeline, error safety net)
  intent_classifier.py      weighted-rule intent detection
  entity_extractor.py       stops (exact + fuzzy), time, preferences, unknown places
  dialogue_manager.py       slot filling, context merge, decision engine, tool sequencing
  tool_registry.py          L4: tool specs, argument checking, execution, audit logging
  route_service.py          route lookup (direct + 1 transfer), comparison
  schedule_service.py       timetable lookup, depart-after / arrive-by, transfers
  memory_manager.py         L5: sessions, history, journey state, journey history
  response_generator.py     controlled templates (no invented facts)
  validators.py             input, time, preference, journey, itinerary validation
  config.py                 .env loader
database/database.py   SQLite schema + connection
data/                  synthetic GTFS-lite CSVs + generate_dataset.py
tests/                 pytest suite (routes, schedules, validation, memory, conversation, UI)
scripts/run_evidence.py  documented test executions → evidence/
docs/  report/  evidence/  CONTRIBUTIONS.md  STREAM_LINK.txt  DEVLOG.md
```

## Tests

`python -m pytest -q` runs 127 tests (no network needed; LLM tests use a `FakeLLM`): unit tests per module, end-to-end tests for UC1–UC5, negative tests,
a simulated tool failure and a Streamlit UI round trip. `scripts/run_evidence.py` produces the D4 table in
[`evidence/test_results.md`](evidence/test_results.md) from real executions.

## Limitations

* Rule-based NLU: paraphrases outside the cue-word patterns may be misread. Example: a single place
  with no "from"/"to" cue is treated as the destination. A bare hour 1–6 is assumed to be PM.
* Small synthetic network (20 stops, 10 routes, both directions, one timetable for all days). At most one transfer, so
  36 of 380 stop pairs (to/from Bommasandra and Hosa Road) have no route (`evidence/network_coverage.md`).
* LLM mode needs internet and a key, adds network latency per turn, and depends on the free tier's limits;
  the rule-based parser remains the default and the fallback.
* No real-time data, delays, holidays or booking.
* "next bus" always searches from the current (demo) clock and sets the mode to bus.
* Single-user local SQLite. Sessions are not authenticated.

## Phase II (plan only, not implemented)

Live service disruptions and route optimisation (from Appendix A), e.g. delay-aware re-planning and a
multi-transfer optimiser.

## AI-use disclosure

Development was assisted by an AI coding assistant (Claude). See report section 10 and `CONTRIBUTIONS.md`.
Every member has reviewed, run and tested the modules they own.
