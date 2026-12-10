---
title: "Public Transport Journey Helper (P38)"
---

::: cover
*Section 1 – Cover page*

**BITS Pilani – Work Integrated Learning Programmes**

Conversational AI (S1-26_AIMLCZG521)

# Assignment 1 – Phase I: Conversational AI System Design and Core Implementation

## Project P38: Public Transport Journey Helper

**Group 87**

| Member | Registration No. | Role |
|---|---|---|
| Keshav Kumar Kashyap | 2025AA05007 | Dataset, route and schedule tools |
| Likhith B A (Group Coordinator) | 2025AA05017 | Architecture, orchestration, tool calling, UI |
| Nishtala Mythili | 2025AB05082 | Persistent memory and context management |
| Ramesh Chaudhary | 2025AA05931 | Validation, NLU, testing and evaluation |

Report status: **DRAFT {{DATE}}**. Fields marked *PENDING* must be completed before submission.
:::

# 2. Abstract and objective

City commuters usually plan bus and metro trips with tools that expect every detail up front, and they have to
start again whenever a detail changes. We built a **conversational journey assistant** that collects the source,
destination, departure or arrival time and travel preferences across several turns. It asks only for missing
information, calls **mock route and schedule lookup functions** over a synthetic city transit dataset, ranks options
by the user's preference, and keeps the trip in **persistent SQLite memory**. Follow-ups such as *"what if I leave at
9?"* or *"change the destination to Whitefield"* therefore work without repetition, even after the application restarts.

**Objective:** a working, reproducible Python application that implements the L1–L3 conversation core and two
evidenced L4–L8 capabilities, **L4 tool/function calling** and **L5 memory**. All transport facts must come from
tool results, and everything must run offline at zero cost. An optional parser using an open NVIDIA-hosted model
(`NLU_MODE=llm`) can replace the rule-based parser, with the rules kept as default and fallback.

**Results in brief:** 140/140 automated tests pass. The 10 documented executions (5 use cases + 5 negative/edge cases)
pass on real output in **both** parser modes: rules, and the live NVIDIA model (23 calls, 0 fallbacks). A search turn
takes ≈ 7 ms in rules mode; the NVIDIA parser adds a median ≈ 4.9 s per message. On a 65-utterance labelled set
the rules reach 96.9 % intent accuracy against 86.2 % for the NVIDIA model, so the rules stay the default.

# 3. Problem statement, scope, L1–L8 mapping, capabilities, requirements and use cases

**Project allocation.** P = ((A + B + C + D) mod 50) + 1 with A = 5007, B = 5017, C = 5082, D = 5931:
5007 + 5017 + 5082 + 5931 = 21037; 21037 mod 50 = 37; P = 38 → **P38 Public Transport Journey Helper**
(Appendix A: *capture source, destination and timing preferences; call mock route/schedule functions and preserve
trip context; L4, L5*).

**(a) Domain and problem.** Urban bus and metro journey planning. Users must find connecting routes, the next
suitable service for a departure or arrival time, and compare options. Form-based planners lose context on every
change, and ungrounded answers cannot be trusted.

**(b) Intended users.** Daily commuters, students and visitors, often typing short and incomplete messages on mobile.

**(c) Why conversational.** Users give partial information. Dialogue fills gaps one slot at a time, lets users
change a single detail, and supports quick follow-ups ("next bus", "cheapest", "alternatives").

**(d) Scope.** *In:* English text journeys over 20 simulated stops and 10 bus/metro routes (both directions); direct and
one-transfer itineraries; depart-after and arrive-by; mode and optimisation preferences; clarification;
modification; recall; persistent sessions; input, tool and output validation.
*Out:* real BMTC/Namma Metro data, delays, booking/payment, maps, voice, multilingual input, user accounts,
more than one transfer, and all L9–L16 features.

**(e) Measurable success criteria.**

| ID | Criterion | Target | Observed |
|---|---|---|---|
| SC1 | Five use cases execute with the expected action | 5/5 | 5/5 (T01–T05) |
| SC2 | Negative/edge inputs produce a controlled, correct reply | ≥ 2 | 5/5 (T06–T10) |
| SC3 | Unchanged slots retained after a modification (UC3 turn 4) | 100 % | source + time retained |
| SC4 | Context recalled after an application restart | yes | yes (T05 and a real server restart, Fig. 6) |
| SC5 | Results turns log tool calls | 100 % | 100 % (`tool_calls_log.csv`) |
| SC6 | Automated tests | all pass | 140/140 |

**Functional requirements.**
FR1: extract source, destination, time (depart/arrive) and preferences, including aliases and typos.
FR2: ask for each missing required slot.
FR3: keep context and update only changed slots.
FR4: call route, schedule, comparison and validation functions by intent.
FR5: present ranked options with times, duration, fare, transfers and intermediate stops.
FR6: persist sessions, messages, state, history and tool calls in SQLite.
FR7: recall and reset journeys.
FR8: handle empty, unknown, same-stop, invalid-time, unsupported, no-route, no-schedule and tool-failure cases.

**Non-functional requirements and constraints.** Windows 11 / Python 3.10+, no paid API or GPU, deterministic
and explainable, < 1 s per turn, grounded output with a demo-data disclaimer, synthetic data only.

**L1–L8 lesson mapping.**

| Lesson | Topic | Use in this project | Code |
|---|---|---|---|
| L1 | Agent / conversation workflow | Per-turn pipeline and goal/action loop | `conversation_manager.py`, `dialogue_manager.py` |
| L2 | Controlled outputs | Template responses filled only from tool output; itinerary validation; disclaimer | `response_generator.py`, `validators.py` |
| L3 | Architecture | Modular NLU → dialogue manager → tools → memory → response; error handling | `src/` |
| **L4** | **Tools / function calling (selected)** | 6 registered tools with schemas, intent-driven invocation, audit log | `tool_registry.py`, `route_service.py`, `schedule_service.py` |
| **L5** | **Memory (selected)** | Working memory (journey frame) + episodic memory (history) in SQLite | `memory_manager.py`, `database/database.py` |
| L6 | Semantic retrieval | Not used: structured timetable needs exact lookup, not embeddings | – |
| L7–L8 | Grounded RAG | Not used as RAG; the grounding principle is applied through tool results | – |

**Why L4 + L5.** Timetable answers are exact and must be **computed by functions** over structured data. Journey
planning is **multi-turn and revisable**, so the assistant must remember and selectively update context.
**Phase II plan (not implemented):** live service disruptions and route optimisation.

**Use cases.**

| ID | Task goal | User input (prior context) | Expected operation | Tool / memory action | Expected response | Success condition | Lessons |
|---|---|---|---|---|---|---|---|
| UC1 | Plan in one message | "Bus from Majestic to Electronic City at 8:30 am" (none) | Extract all slots, validate, search | validate_departure_time, validate_preference, find_routes, find_trips, compare_routes; state saved | Ranked bus options with times, duration, fare, via stops | action = results; 3 search tools logged | L1–L4 |
| UC2 | Plan from incomplete info | "I need to go to Whitefield" → "from Majestic" → "now" (none) | Slot filling | `awaiting` slot updated; tools only when complete | Two clarifications, then results | actions ask_source, ask_time, results | L1–L3, L5 |
| UC3 | Follow-up and modify | "Majestic to Electronic City" → "next available bus" → "what if I leave at 9 AM?" → "change the destination to Whitefield" (stored frame) | Merge one slot, keep others, re-plan | read/update journey_state; tools re-invoked | Turn 4: Majestic → Whitefield at 9 AM | source + time retained | L4, L5 |
| UC4 | Preferences and comparison | "…at 8:30 am" → "metro only, cheapest" → "show me alternatives" (stored frame) | Validate preferences, filter, rank | validate_preference, compare_routes | Metro options by fare; up to 5 alternatives | mode = metro, optimise = cheapest | L4, L5 |
| UC5 | Resume after restart; reset | "HSR Layout to Whitefield, arrive by 6 pm" → *restart* → "what was my last journey?" → "start a new journey" | Load from SQLite, recall, archive | journey_history read; reset_state | Correct recall, then asks for a new source | recall correct; state cleared | L5 |

# 4. Architecture, goal/action loop, conversation state and justification

![Figure 1 – Overall system architecture (state READ by the dialogue manager, WRITTEN by the orchestrator)](../docs/diagrams/diagram1.png)

![Figure 2 – Component-level workflow for one turn, including validation, tool sequence, error branches and state persistence](../docs/diagrams/diagram2.png)

**Goal/action loop.** Each turn: (1) merge newly extracted entities into a copy of the stored frame; (2) validate
(unknown stop, same source/destination, time via `validate_departure_time`, preferences via `validate_preference`);
(3) if a required slot (source, destination, time) is missing, ask for it and record `awaiting`; (4) if complete,
call `find_routes` → `find_trips` → output validation → `compare_routes`; (5) build the response from tool output
and persist the state, history and messages.

**Components and interfaces.**

| Component | Responsibility | Interface |
|---|---|---|
| ConversationManager | pipeline order, persistence, safety net | `handle(session_id, text) → BotReply` |
| EntityExtractor | stops (exact + fuzzy) and roles, unknown places, time, preferences | `extract(text) → Entities` |
| IntentClassifier | weighted rules + entity evidence + awaiting slot | `classify(text, Entities, awaiting) → IntentResult` |
| DialogueManager | merge, validate, ask, decide tool sequence | `handle(sid, turn, IntentResult, Entities, state) → TurnOutcome` |
| ToolRegistry | schema check, execute, time, contain errors, log | `call(name, **args) → ToolResult` |
| RouteService / ScheduleService | route search, ranking / timetable search | `find_routes`, `compare_routes` / `find_trips` |
| MemoryManager | sessions, history, working + episodic memory, tool audit | `get_state`, `save_state`, `reset_state`, `add_journey`, `log_tool_call` |
| ResponseGenerator | controlled templates | state + itineraries → text |

**Conversation state.** `journey_state.slots_json` = `{source, destination, time_min, time_type, time_is_now, mode,
optimise, awaiting, last_results}`. It is read before intent classification and written after every turn.
`journey_history` stores a snapshot whenever results are shown or a journey is reset. `messages` stores the dialogue,
and `tool_calls` stores every invocation with arguments, status and latency.

**Technology justification.**

| Choice | Alternatives | Reason | Trade-off |
|---|---|---|---|
| Rule-based NLU (regex + difflib) | local LLM, spaCy, sklearn | no API/GPU, deterministic, explainable | phrasing coverage |
| Frame-based dialogue manager | LLM planner | testable goal-oriented logic | less flexible |
| Custom ToolRegistry | LangChain | same schema/dispatch idea, no heavy dependency, full logging | self-maintained |
| SQLite | JSON file, Redis, session_state | zero install, ACID, survives restart | single-user |
| pandas + GTFS-lite CSV | flat CSV | extensible, mirrors real GTFS | in-memory |
| Streamlit | Gradio, FastAPI | fast chat UI; sidebar exposes memory + tools | full re-run per input |

**Latency, reliability, cost.** Measured: `find_routes` ≈ 0.35 ms, `find_trips` ≈ 0.3 ms (max 2.1 ms), full search
turn including SQLite writes ≈ 7 ms (6.6 ms average over 30 turns). Rules mode makes no network calls; LLM mode adds
one HTTPS call per message (median ≈ 4.9 s in the live run, 15 s timeout). A fixed demo clock (`TRANSPORT_DEMO_NOW`) makes
results reproducible. Invalid values are never written to memory, and tool exceptions are contained and reported.
Cost: zero (open-source only).

# 5. Implementation details

**L1–L3 core.** Input is checked (`validate_user_input`: empty, > 300 characters, no alphanumerics), normalised and passed
to the `EntityExtractor`. Stops are matched longest-alias-first, then fuzzily (difflib, cutoff 0.82) for typos such as
"whitfeild". Roles come from cue words ("from" → source; "to"/"destination" → destination). Times are parsed by regex
into minutes and validated ("25:70" is rejected), with "by/before/arrive" marking an arrival time. The
`IntentClassifier` scores 11 intents with weighted regex cues plus entity evidence. A message answering an open
question becomes `provide_info`. Responses are templates filled from state and tool output only, and always end with a
demo-data disclaimer.

**L4 tool calling.** Six tools are registered with name, description and parameter schema. The dialogue manager
selects them by intent and frame state, e.g. `modify_journey` re-runs the search, while `next_departure` sets time = now
and sorts by departure instead of calling `compare_routes`.

```python
def call(self, name, session_id="-", turn=0, **args) -> ToolResult:
    spec = self.tools.get(name)
    err = self._check_args(spec, args)          # required args, types, no extras
    try:
        res = ToolResult(name, True, data=spec.func(**args), args=args)
    except Exception as e:                       # tool failure is reported, never hidden
        res = ToolResult(name, False, error=f"tool_exception: {e}", args=args)
    self.memory.log_tool_call(session_id, turn, name, args, status, summary, latency_ms)
```
*(abridged from `src/tool_registry.py`)*

Example logged call (T03 turn 4): `find_routes {"source": "MAJ", "destination": "WHF", "mode": "bus"} → ok`, followed by
`find_trips` and `compare_routes`.

**L5 memory.** `MemoryManager` stores working memory (the journey frame) and episodic memory (journey history and
messages) in SQLite. `DialogueManager._merge` applies only the slots present in the new message to a copy of the
frame. It rolls back conflicting updates (same source/destination) and never stores unknown places or invalid times.
"Start a new journey" archives the frame (`status = closed`) before clearing it. The Streamlit UI keeps the session id
in the URL, so a page reload or server restart resumes the same conversation.

**Error handling.** Empty or unreadable input, unknown stop (with the closest suggestion), same source and destination,
invalid time, unsupported requests (booking, live data, weather), no route for a mode (with a check of other modes),
no schedule (with the first departure of the day), tool exceptions, and a last-resort handler in `ConversationManager`.

**Optional LLM parser (`NLU_MODE=llm`).** When enabled, `ConversationManager` builds a context from memory
(`build_llm_context`: current frame with stop names plus the last four turns), sends it with the message to an open
model on NVIDIA's OpenAI-compatible endpoint (`NvidiaLLMClient`, 15 s timeout), and parses the JSON reply in
`llm_nlu.parse`. Every returned value is re-validated (stops through `resolve_stop`, time through `validate_time`,
preferences through `validate_preference`), so a hallucinated stop is reported as unknown and never stored. Any failure
(no key, timeout, invalid JSON, unknown intent) falls back to the rule-based parser. Each call is logged in the
`llm_calls` table, and the reply records which parser was used. Route, schedule and fare facts still come only from the
L4 tools, and the rule-based parser remains the default, so the application runs without any API key.

# 6. Executed scenarios (actual outputs)

All outputs below come from real executions. Full unedited transcripts with entities, every tool call, latency and the
SQLite state after each turn are in `evidence/transcripts/T01–T10.md`. The demo clock was set to 08:00. Figures 3–6 were captured automatically (Playwright + Chrome) from the real Streamlit app running in the Linux development environment. The same app was also run on the coordinator's Windows 11 machine (UC1 output identical); Windows captures can replace these.

![Figure 3 – UC3 turn 4: destination changed to Whitefield while source (Majestic) and time (9:00 AM) are retained; sidebar shows the L5 trip context and L4 tool calls](../evidence/screenshots/uc3_turn4.png)

![Figure 4 – UC4: "metro only, cheapest" validated and applied; metro-only options ranked by fare](../evidence/screenshots/uc4_turn2.png)

![Figure 5 – Negative input: unknown stop "Mars" rejected with a suggestion and not stored](../evidence/screenshots/neg_turn1.png)

![Figure 6 – UC5: after stopping and restarting the Streamlit server and reopening the same session URL, the previous journey is recalled from SQLite](../evidence/screenshots/uc5_after_server_restart.png)

{{SCENARIO_EXCERPTS}}

**Same scenarios with the live NVIDIA parser.** `python scripts/run_evidence.py --nlu llm` re-ran T01–T10 with
`NLU_MODE=llm` and model `nvidia/nemotron-3.5-super-vl-120b-a12b`. Transcripts in `evidence/llm/transcripts/` show,
for every turn, which parser answered and its latency.

{{LLM_SUMMARY}}

# 7. Test plan and results

**Plan.** (1) 140 pytest tests, none needing the network: unit tests per module (routes, schedules, dataset
validation, validators, NLU regressions, memory, memory inspector, LLM client, LLM parser, tool registry), end-to-end
conversation tests for UC1–UC5, negative tests, a simulated tool outage, LLM-mode integration tests with a fake model
(valid answer, timeout, missing key, wrongly typed fields, hallucinated stop, follow-up context) and Streamlit UI round
trips (`python -m pytest -q`). (2) Ten documented executions generated by `scripts/run_evidence.py`, where pass/fail is
decided automatically from the real reply and state, run in rules mode and with the live NVIDIA parser.

{{TEST_TABLE}}

**Experiments** (each owned by one member; full reports in `evidence/`).

| Experiment (owner) | Method | Result |
|---|---|---|
| Network coverage (Keshav) | `find_routes` on every ordered stop pair, before/after adding route B107 and 2 stops | 306/306 pairs reachable before; 344/380 (90.53 %) after. B107 added 38 journeys, but 36 pairs to/from the new stops need two transfers |
| Dataset integrity (Keshav) | 13 automated checks: references, offsets, service hours, aliases, inbound = reverse, reachability | 13/13 pass (`evidence/dataset_validation.md`) |
| NLU evaluation (Ramesh) | 65 labelled utterances (15 held out, never tuned on), before/after fixing 3 failure patterns | Dev intent 92.0 % → 100 %; holdout intent 80.0 % → 86.7 %; holdout exact-frame 73.3 % (unchanged) |
| Rules vs NVIDIA parser (Keshav, Ramesh) | Same 65 utterances, live model `nemotron-3.5-super-vl-120b-a12b` | Intent: rules 96.9 %, LLM 86.2 %; holdout intent tied at 86.7 %; holdout exact-frame LLM 80.0 % vs 73.3 %; median latency 0.43 ms vs 2,405 ms |
| Memory benchmark (Mythili) | 3 restarts, 20 interleaved sessions, 1,000 calls per operation (Apple M1 Pro) | Persistence and isolation PASS; p50 `get_state` 0.008 ms, `add_message` 0.41 ms, `build_llm_context` 0.21 ms |

**Limitations and known failure modes.**

* Rule-based NLU: phrasings outside the cue patterns can be misread. A single place without a cue is taken as the
  destination, and a bare hour 1–6 is assumed to be PM.
* "Next bus" always searches from the current (demo) clock and switches the mode to bus.
* Small synthetic network (20 stops, 10 routes, one timetable for all days), at most one transfer, simulated fares;
  36 of 380 stop pairs have no route within one transfer (`evidence/network_coverage.md`).
* LLM mode needs internet and a free NVIDIA key, adds ≈ 2–5 s per message (one live call took 10.7 s against a 15 s
  timeout) and depends on free-tier limits. In our evaluation it was *less* accurate than the rules overall, so it
  remains optional.
* No real-time data, delays, holidays or booking. Not connected to any official service.
* Single-user local SQLite with no authentication. A cloud-synced folder (OneDrive) can lock the database file.

# 8. Contribution matrix

| Member | Reg. No. | Technical contribution | Files / functions | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|---|
| Keshav Kumar Kashyap | 2025AA05007 | Network extension (2 stops, route B107), `get_route_details` tool, dataset validation, coverage experiment, NVIDIA LLM client with retry, live NVIDIA comparison | `data/generate_dataset.py`, `src/route_service.py`, `src/llm_client.py`, `src/tool_registry.py` (`to_openai_tools`), `scripts/validate_dataset.py`, `scripts/network_coverage.py` | *PENDING* | coverage run, LLM client | PR #1, PR #6; commits `a800fb2`, `b815e24`, `cb37184`, `4232bb2`, `ddeb9ba`; review of `validators.py` |
| Likhith B A | 2025AA05017 | Architecture, baseline implementation, orchestration, tool registry, dialogue manager, UI, OpenSpec plan, LLM integration (`NLU_MODE`), PR reviews and merges, evidence, report | `src/conversation_manager.py`, `src/tool_registry.py`, `src/dialogue_manager.py`, `src/response_generator.py`, `src/llm_types.py`, `app.py`, `cli.py`, `scripts/run_evidence.py` | *PENDING* | UC1, UC3, UC4, LLM mode + fallback | PR #5; commits `7465900`, `7ab14f0`, `c8c64f1`, `e7a067b`, `26c8afc`; reviews of PR #1, #2, #4, #6 |
| Nishtala Mythili | 2025AB05082 | Session management (list/summary/export/purge), memory inspector CLI, LLM context builder, `llm_calls` log, memory benchmark, session picker in UI | `database/database.py`, `src/memory_manager.py`, `scripts/inspect_memory.py`, `scripts/memory_benchmark.py` | *PENDING* | UC5 restart + inspector | PR #4; commits `d62b8b3`, `27e4679`, `fe967fc`, `2281ce3`; review of `route_service.py` + `schedule_service.py` |
| Ramesh Chaudhary | 2025AA05931 | Labelled NLU set (65), evaluation script, 3 NLU fixes with regression tests, LLM parser with validation and fallback | `src/entity_extractor.py`, `src/intent_classifier.py`, `src/llm_nlu.py`, `scripts/eval_nlu.py`, `tests/data/nlu_labelled.csv` | *PENDING* | negative inputs, NLU evaluation | PR #2; commits `f8a1a7c`, `74b38b0`, `d1cae5f`, `40dd570`, `31898f4`; review of `dialogue_manager.py` |

Technical challenges resolved and cross-module reviews: `docs/contrib/<name>.md` and `docs/reviews/<name>_review.md`.

# 9. Reproduction instructions, links and references

```powershell
git clone https://github.com/likhithba/Public_Transport_helper.git ; cd Public_Transport_helper
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt ; copy .env.example .env
python -m pytest -q                 # 140 tests, no network needed
python scripts\run_evidence.py      # regenerates evidence/ (T01–T10, rules parser)
python scripts\run_evidence.py --nlu llm   # same tests with the NVIDIA parser (needs NVIDIA_API_KEY in .env)
streamlit run app.py                # http://localhost:8501
```

* GitHub repository: https://github.com/likhithba/Public_Transport_helper (tag `assignment-1`: *PENDING*)
* Microsoft Stream video: *PENDING* (also in `STREAM_LINK.txt`)

**References.** Python 3 documentation (`sqlite3`, `re`, `difflib`); pandas documentation; Streamlit
documentation (chat elements, `st.query_params`, `AppTest`); pytest documentation; Google, *General Transit Feed
Specification (GTFS) reference* (the table layout our synthetic dataset imitates); Jurafsky & Martin, *Speech and
Language Processing* (3rd ed. draft), chapter on chatbots and dialogue systems (frame-based dialogue / slot filling);
course handout L1–L8.

# 10. AI-tool use disclosure

| Member | Tool | Purpose | Parts assisted | Verification |
|---|---|---|---|---|
| Likhith B A | Claude (Anthropic), AI coding assistant | Requirement analysis, architecture design, code generation, debugging, test design, PR review support, documentation drafting | Baseline version of all source modules, tests, evidence script, Mermaid diagrams, README, docs, this report, the OpenSpec plan and the LLM integration wiring | Ran the app on Windows 11, ran all tests and the evidence scripts in both modes, reviewed every PR |
| Keshav Kumar Kashyap | ChatGPT | Understanding issues, debugging, exploring approaches, extra test cases, documentation | See `docs/contrib/keshav.md` §5 | Ran the full suite and the live NVIDIA evaluation |
| Ramesh Chaudhary | Claude / Gemini coding assistants | Initial scaffolding, rule-pattern debugging, test-case brainstorming, documentation formatting | See `docs/contrib/ramesh.md` §5 | Ran the full suite and `run_evidence.py`; built the labelled set by hand |
| Nishtala Mythili | Claude (Claude Code CLI) | Implementing session management, inspector CLI, benchmark, LLM context and call log, tests, cross-module review; drafting documents | See `docs/contrib/mythili.md` §5 | Read the full diff before PR #4, made the design decisions, ran the full suite and the benchmark on her machine |

**Runtime component (not a development aid):** the optional LLM parser calls the NVIDIA-hosted open model
`nvidia/nemotron-3.5-super-vl-120b-a12b` (build.nvidia.com). It only interprets user messages; every value it returns
is re-validated, and it never generates routes, times or fares (results in `evidence/llm/`, `evidence/nlu_comparison.md`).

Representative prompt: the group supplied the assignment brief and a structured development prompt (P38 scope, L4 + L5,
stack constraints, academic-integrity rules). All test results and screenshots in this report come from real executions
of the code. None were written by hand.
