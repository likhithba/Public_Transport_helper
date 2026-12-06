# D1. Problem definition and use cases (Group 87 · P38)

## Project allocation
| Member | BITS ID | Last 4 digits |
|---|---|---|
| Keshav Kumar Kashyap | 2025AA05007 | A = 5007 |
| Likhith B A | 2025AA05017 | B = 5017 |
| Nishtala Mythili | 2025AB05082 | C = 5082 |
| Ramesh Chaudhary | 2025AA05931 | D = 5931 |

P = ((5007 + 5017 + 5082 + 5931) mod 50) + 1 = (21037 mod 50) + 1 = 37 + 1 = **P38, Public Transport Journey Helper**.
Appendix A challenge: *capture source, destination and timing preferences; call mock route/schedule functions and
preserve trip context (L4, L5).*

## Title
Public Transport Journey Helper: a stateful conversational trip planner with tool calling and persistent memory.

## Abstract
City commuters plan bus and metro trips with apps that expect every field to be filled in up front, and
they have to start again whenever a detail changes. We built a conversational assistant that collects
journey details across turns, asks only for what is missing, calls route and schedule lookup functions over
a synthetic city transit dataset, ranks options by the user's preference, and remembers the trip in SQLite.
Users can then ask "what if I leave at 9?" or "change the destination to Whitefield" without repeating
themselves. The system is rule-based and explainable. It runs offline with no paid APIs, and every
transport fact it shows comes from a tool result.

## (a) Domain and problem
Urban public transport (bus + metro) journey planning. Commuters need to:
1. Find which route(s) connect two places.
2. Know when the next suitable service runs for a departure or arrival time.
3. Compare options (fast, cheap, direct).
4. Revise a plan quickly.

Form-based planners lose context on every change. Answers also cannot be trusted when they are not grounded in a timetable.

## (b) Intended users
Daily commuters, students and visitors in a city bus/metro network. They are often on mobile, typing short and
incomplete messages.

## (c) Why a conversational interface
* Users naturally give **partial** information ("I need to get to Whitefield"). Dialogue can fill the gaps one at a time.
* Plans change mid-conversation. Multi-turn context lets the user change **one** detail ("leave at 9 instead").
* Follow-ups like "next bus", "alternatives" and "cheapest" are faster to type than re-filling a form.

## (d) Scope
**In scope (Phase I):** journey requests in English text; 18 simulated stops, 9 routes (bus + metro, both directions);
direct and one-transfer itineraries; depart-after and arrive-by times; mode (bus/metro/any) and optimisation
(fastest/cheapest/fewest transfers) preferences; clarification questions; context modification; journey recall;
persistent sessions; input, tool and output validation.

**Out of scope:** live or real BMTC / Namma Metro data, delays, disruptions, ticket booking or payment, maps/GPS,
voice, multilingual input, user accounts, more than one transfer, L9–L16 features.

## Functional requirements
| ID | Requirement |
|---|---|
| FR1 | Extract source, destination, time (depart/arrive) and preferences from free text, including alias and typo forms |
| FR2 | Ask a clarification question for each missing required slot (source, destination, time) |
| FR3 | Keep journey context across turns and update only the slot the user changes |
| FR4 | Call route lookup, schedule lookup, comparison and validation functions according to intent |
| FR5 | Present up to 3 ranked options (5 for alternatives) with times, duration, fare, transfers, intermediate stops |
| FR6 | Persist sessions, messages, journey state, journey history and tool calls in SQLite |
| FR7 | Recall the current and last journey; start a new journey (archive + reset) |
| FR8 | Handle empty, unknown-stop, same-stop, invalid-time, unsupported, no-route, no-schedule and tool-failure cases with explicit messages |

## Non-functional requirements and constraints
* Runs locally on Windows 11 / Python 3.10+, free, no API keys (constraint: no paid LLM available).
* Deterministic and explainable: all four members must explain their modules in a viva.
* Response latency < 1 s per turn on a laptop. Measured: ~8 ms average for a full search turn.
* Grounded output: no transport fact without a tool result. Every response carries a demo-data disclaimer.
* Only synthetic data; no personal data or credentials are stored.

## Measurable success criteria
| ID | Criterion | Target |
|---|---|---|
| SC1 | All five use cases execute in the real application with the expected action | 5/5 |
| SC2 | Negative/edge tests produce a controlled, correct message | ≥ 2 (we run 5) |
| SC3 | In UC3 turn 4, unchanged slots (source, time) are retained after a destination change | 100 % |
| SC4 | Trip context is recalled after an application restart (same session id) | Yes |
| SC5 | Every results turn shows tool calls logged in `tool_calls` | 100 % |
| SC6 | Automated test suite | all pass |

## L1–L8 lesson mapping
| Lesson | Topic (handout) | Used in P38 Phase I | Where |
|---|---|---|---|
| L1 | Agent / conversation workflow | Per-turn pipeline and goal/action loop | `conversation_manager.py`, `dialogue_manager.py` |
| L2 | Controlled outputs | Template responses filled only from tool output; itinerary output validation; disclaimer | `response_generator.py`, `validators.validate_itinerary` |
| L3 | Architecture | Modular NLU → DM → tools → memory → NLG; error handling | whole `src/` |
| **L4** | **Tools / function calling** | **Selected.** 6 registered tools with argument schemas, intent-driven invocation, audit log | `tool_registry.py`, `route_service.py`, `schedule_service.py` |
| **L5** | **Memory** | **Selected.** Working memory (journey slots) + episodic memory (history) in SQLite, survives restart | `memory_manager.py`, `database/database.py` |
| L6 | Semantic retrieval | Not used: the data is a structured timetable, so exact lookup is more reliable than embeddings | - |
| L7–L8 | Grounded RAG | Not used as RAG. The "grounding" principle is applied through tool results | - |

### Why L4 and L5 fit this domain
Timetable questions have exact answers, so they should be computed by **functions** over structured data, not
generated (L4). Journey planning is naturally **multi-turn and revisable**: the assistant must remember what the user
already said and change only what they change (L5). These are also the two capabilities Appendix A prescribes for P38.

### Phase II enhancement (plan only)
Live service disruptions and route optimisation: a delay feed tool and a multi-transfer optimiser.
Not implemented or claimed in Phase I.

## Use-case table (≥ 5 genuinely different scenarios)
| ID | Task goal | User input | Prior context | Expected system operation | Tool / memory action | Expected response | Success condition | Lessons |
|---|---|---|---|---|---|---|---|---|
| UC1 | Plan a trip in one message | "Bus from Majestic to Electronic City at 8:30 am" | none | Extract all slots → validate → search | `validate_departure_time`, `validate_preference`, `find_routes`, `find_trips`, `compare_routes`; state + history saved | Ranked bus options with times, duration, fare, via-stops | action = results and all three route/schedule tools logged | L1–L4 |
| UC2 | Plan from incomplete info | "I need to go to Whitefield" → "from Majestic" → "now" | none | Slot filling: ask source, then time | `journey_state.awaiting` updated each turn; tools only when complete | Clarification questions, then results | actions = ask_source, ask_time, results; no known slot re-asked | L1–L3, L5 |
| UC3 | Follow-up and modify | "Majestic to Electronic City" → "next available bus" → "what if I leave at 9 AM?" → "change the destination to Whitefield" | slots from earlier turns | Merge: change one slot, keep the rest; re-plan | Read/update `journey_state`; re-invoke tools each turn | Turn 4: Majestic → Whitefield at 9 AM | source and time retained in turn 4; tools re-called | L4, L5 |
| UC4 | Use preferences and compare | "Majestic to Electronic City at 8:30 am" → "metro only, cheapest" → "show me alternatives" | trip stored | Validate preference, filter mode, rank by fare | `validate_preference`, `compare_routes(optimise=cheapest)` | Metro-only options sorted by fare; up to 5 alternatives | mode = metro, optimise = cheapest, comparison tool called | L4, L5 |
| UC5 | Resume after restart; new trip | "HSR Layout to Whitefield, arrive by 6 pm" → *(restart)* → "what was my last journey?" → "start a new journey" | trip from before restart | Load session from SQLite, recall, archive and reset | `journey_history` read; `reset_state` archives | Recalls HSR Layout → Whitefield; then asks for a new source | recall correct after restart; state cleared | L5 |
| N1 | Reject bad locations | "from Mars to Whitefield at 9 am"; "Majestic to Majestic" | none | Validation before tools | unknown stop not stored; no tool call for same stop | Error + suggestion / different-stop request | no invalid value written to memory | L1–L3 |
| N2 | Reject bad time, keep context | "Majestic to Whitefield" → "at 25:70" → "9:15 am" | trip stored | Time validation | state kept | "25:70 is not a valid time" then results | destination retained | L2, L5 |
| E1 | No service available | "Majestic to Electronic City at 11:30 pm" | none | Schedule returns 0 trips | `find_trips` → [] then first departure lookup | "No scheduled service ... first departure of the day is at 5:10 AM" | nothing invented | L2, L4 |
