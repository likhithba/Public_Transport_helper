# D2. System architecture (Group 87 · P38)

## Diagram 1: Overall system architecture

```mermaid
flowchart LR
    U(["User"]) --> UI["Streamlit UI (app.py) / CLI (cli.py)"]
    UI --> CM["ConversationManager<br/>per-turn orchestrator"]

    subgraph CORE ["L1-L3 Conversation core"]
        CM --> IV["Input validation<br/>validators.validate_user_input"]
        IV --> NS{"NLU_MODE"}
        NS -- "rules (default)" --> EE["EntityExtractor<br/>stops, time, preferences"]
        NS -- "rules (default)" --> IC["IntentClassifier<br/>weighted rules"]
        NS -- "llm" --> LP["LLM parser (llm_nlu)<br/>JSON -> validate stops, time, prefs"]
        LP -- "any failure: fallback" --> EE
        LP --> DM
        EE --> DM["DialogueManager<br/>slot filling + decision engine"]
        IC --> DM
        DM --> RG["ResponseGenerator<br/>templates + output validation"]
    end

    subgraph L4 ["L4 Tool calling"]
        TR["ToolRegistry<br/>schema check, execute, time, log"]
        TR --> RS["RouteService<br/>find_routes, compare_routes, resolve_stop"]
        TR --> SS["ScheduleService<br/>find_trips"]
        TR --> VT["Validators<br/>validate_preference, validate_departure_time"]
    end

    subgraph L5 ["L5 Persistent memory"]
        MM["MemoryManager"]
        DB[("SQLite<br/>sessions, messages,<br/>journey_state, journey_history,<br/>tool_calls, llm_calls")]
        MM <--> DB
    end

    DM -- "READ state" --> MM
    DM -- "intent-driven calls" --> TR
    TR -- "audit log" --> MM
    LP <-- "HTTPS, timeout 15 s" --> NV["NVIDIA OpenAI-compatible endpoint<br/>(NvidiaLLMClient, optional key)"]
    MM -- "build_llm_context" --> LP
    LP -- "log_llm_call" --> MM
    RS --> CSV[("Synthetic CSV dataset<br/>stops, routes, route_stops, trips")]
    SS --> CSV
    RG --> CM
    CM -- "WRITE state + messages" --> MM
    CM --> UI
```

## Diagram 2: Component-level conversational workflow (one turn)

```mermaid
flowchart TD
    A["User message"] --> B{"validate_user_input<br/>empty / too long / no content?"}
    B -- invalid --> E0["Controlled error reply"]
    B -- ok --> C["Normalise text"]
    C --> F[("READ journey_state<br/>from SQLite")]
    F --> NM{"NLU_MODE"}
    NM -- rules --> D["EntityExtractor: stops, unknown places,<br/>time + depart/arrive, mode, optimise"]
    D --> G["IntentClassifier<br/>(uses awaiting slot from state)"]
    NM -- llm --> L1[("build_llm_context:<br/>frame + last 4 turns")]
    L1 --> L2["NVIDIA LLM -> JSON"]
    L2 --> L3{"JSON valid, intent allowed?<br/>stops via resolve_stop,<br/>time via validate_time"}
    L3 -- "no / timeout / no key" --> D
    L3 -- yes --> LG[("log_llm_call")]
    G --> H{"Intent"}
    LG --> H
    H -- greeting/help --> R0["Template reply"]
    H -- unsupported --> R1["Refuse: booking, live data, weather"]
    H -- recall_journey --> R2[("READ journey_history")]
    H -- new_journey --> R3[("archive + reset journey_state")]
    H -- "plan / provide_info / modify /<br/>next / alternatives / set_preference" --> M["Merge entities into frame (copy)"]
    M --> V{"Validate frame<br/>unknown stop? same stop?<br/>tool: validate_departure_time<br/>tool: validate_preference"}
    V -- "error, nothing changed" --> E1["Explain error, keep old context"]
    V -- ok --> S{"Required slots<br/>source, destination, time?"}
    S -- missing --> Q["Ask clarification<br/>set awaiting = slot"]
    S -- complete --> T1["tool: find_routes"]
    T1 -- "0 options" --> E2["No route for mode<br/>(check other modes)"]
    T1 --> T2["tool: find_trips"]
    T2 -- "0 trips" --> E3["No service at that time<br/>+ first departure"]
    T2 --> OV["Output validation<br/>validate_itinerary"]
    OV --> T3["tool: compare_routes<br/>(or sort by departure for 'next')"]
    T3 --> RG["ResponseGenerator<br/>ranked options + disclaimer"]
    RG --> W[("WRITE journey_state,<br/>journey_history, messages")]
    Q --> W
    E1 --> W
    E2 --> W
    E3 --> W
    R0 --> W
    R1 --> W
    R2 --> W
    R3 --> W
    E0 --> W
    W --> Z["Reply to user"]
    T1 -. "every call logged" .-> TL[("tool_calls")]
    T2 -.-> TL
    T3 -.-> TL
```
In LLM mode the model only interprets the message; every value it returns is re-validated and route/schedule facts
still come only from the tools, so the model cannot invent transport data. Any LLM failure (no key, timeout, invalid
JSON, unknown intent) falls back to the rule-based parser and is logged in `llm_calls`.

Tool failures (exceptions) are caught by `ToolRegistry.call` and logged with status `error`. The dialogue manager then
replies "the … service failed" and keeps the context. Any other unexpected exception is caught in
`ConversationManager.handle`.

## Component responsibilities and interfaces

| Component | Responsibility | Interface (input → output) |
|---|---|---|
| `app.py` / `cli.py` | UI, session id in URL / CLI flag, shows memory + tool log | text → `ConversationManager.handle(session_id, text)` |
| `ConversationManager` | Pipeline order, persistence of messages/state, error safety net | `(session_id, text)` → `BotReply(text, intent, confidence, action, state, entities, tool_calls, turn)` |
| `EntityExtractor` | Stops (exact + fuzzy), role from cue words, unknown places, time, mode, optimise | `text` → `Entities` |
| `IntentClassifier` | Weighted regex rules + entity evidence + awaiting slot | `(text, Entities, awaiting)` → `IntentResult(intent, confidence, scores)` |
| `DialogueManager` | Merge slots, validate, ask, decide tool sequence, format via RG | `(sid, turn, IntentResult, Entities, state)` → `TurnOutcome(text, state, action, changes, errors)` |
| `ToolRegistry` | Register tools with schemas, check args, execute, time, catch errors, log | `call(name, session_id, turn, **args)` → `ToolResult(ok, data, error, latency_ms)` |
| `RouteService` | Stop resolution, direct + 1-transfer routes, intermediate stops, fares, ranking | `find_routes(src, dst, mode)` → `[option]`; `compare_routes(its, optimise, time_type)` → ranked |
| `ScheduleService` | Timetable: depart-after / arrive-by, transfer ≥ 5 min, duration | `find_trips(options, time_min, time_type)` → `[itinerary]` |
| `MemoryManager` | Sessions, history, working + episodic memory, tool audit | `get_state/save_state/reset_state/add_journey/get_journeys/log_tool_call` |
| `ResponseGenerator` | Controlled templates, never invents data | state + itineraries → markdown text |
| `validators` | Input, time, preference, journey, itinerary checks | value → `ValidationResult(ok, value, error)` |

## Technology-choice justification

| Choice | Alternatives considered | Why chosen | Trade-off |
|---|---|---|---|
| Python 3.10+ | - | Course language; team familiarity | - |
| Rule-based NLU (regex + `difflib`) | Local LLM (Ollama), spaCy, sklearn classifier | No API/GPU; deterministic tests; each rule explainable in a viva | Brittle on unusual phrasing (documented limitation) |
| Frame-based dialogue manager | LLM agent planner | Goal-oriented, testable slot logic; maps to L1–L3 | Less flexible than an LLM |
| Custom `ToolRegistry` | LangChain tools | Same schema/dispatch idea without a heavy dependency; full control of logging | We maintain it ourselves |
| SQLite (`sqlite3`) | JSON file, Redis, Streamlit `session_state` | Zero install, ACID, inspectable, survives restarts | Single-user local only |
| pandas + CSV (GTFS-lite) | Single flat CSV, JSON | Easy to inspect/extend; mirrors real GTFS tables | Small data loaded fully in memory |
| Streamlit | Gradio, FastAPI + HTML | Fastest chat UI; sidebar shows memory and tool log for evidence | Re-runs script each input (state therefore read from SQLite) |
| FastAPI (suggested in Appendix A) | - | **Not used**: no external client needs an API in Phase I | Can be added in Phase II |

## Latency, reliability and cost

* **Latency** (measured with `scripts/run_evidence.py` + a 20-turn timing run): `find_routes` ≈ 0.35 ms, `find_trips`
  ≈ 0.3 ms (max 2.1 ms), whole search turn including SQLite writes ≈ 8 ms on average. No network calls.
* **Reliability:** deterministic rules and data; a fixed demo clock (`TRANSPORT_DEMO_NOW`) for reproducible tests.
  Tool exceptions are contained and reported. Unknown or invalid values are never written to memory. Output
  itineraries are re-validated before display.
* **Cost:** ₹0. Only open-source libraries, no API keys, runs on a student laptop.

## What context is kept between turns (L5)
`journey_state.slots_json` holds `source, destination, time_min, time_type, time_is_now, mode, optimise, awaiting,
last_results`. Each turn **reads** it before intent classification (the `awaiting` slot decides how a bare
answer like "Majestic" is interpreted). Each turn **merges** only the entities present in the new message, and
**writes** it back. `journey_history` stores a snapshot each time results are shown (and on reset), which supports
"what was my last journey?". `messages` stores the full dialogue. So memory goes beyond repeating the last
message: it holds a structured, updatable frame and an episodic log, both of which persist across restarts.
