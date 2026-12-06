# Technical design (Group 87 · P38)

## 1. Data model (synthetic GTFS-lite, `data/`)
Generated deterministically by `data/generate_dataset.py`, with no randomness. Every run gives identical files.

| File | Rows | Columns |
|---|---|---|
| `stops.csv` | 18 | stop_id, stop_name, aliases (`|`-separated, lower case, e.g. `ecity|e city|e-city`) |
| `routes.csv` | 18 | route_id (`B101-O` / `B101-I` = outbound/inbound), route_short, route_name, direction, mode, fare_base, fare_per_stop |
| `route_stops.csv` | 82 | route_id, stop_seq, stop_id, offset_min (minutes from first stop) |
| `trips.csv` | 1146 | trip_id, route_id, start_time (HH:MM). Each route runs at a fixed headway between first and last departure |

Fare (simulated) = `fare_base + fare_per_stop × stops travelled`. Arrival at a stop = `start_time + offset_min`.
To extend the network, add a tuple to `STOPS` / `ROUTES` in the generator and re-run it.

## 2. Conversation state (L5 working memory)
```json
{ "source": "MAJ", "destination": "WHF", "time_min": 540, "time_type": "depart",
  "time_is_now": false, "mode": "bus", "optimise": "fastest", "awaiting": null,
  "last_results": [{"routes": "B102", "depart_min": 540, "arrive_min": 610, "duration_min": 70, "fare": 30, "transfers": 0}] }
```
* **Merge rule:** only slots found in the new message overwrite stored ones. Everything else is carried over.
* **Role resolution** for a place without a cue word: the `awaiting` slot if one is open, then an empty destination,
  then an empty source, otherwise it replaces the destination ("what about Whitefield?").
* **Rollback:** an unknown place, a same source/destination pair or an invalid time is reported and *not* stored.
* **Time type:** an explicit cue ("leave", "arrive by") wins. A `modify_journey` turn keeps the previous type.
  Otherwise the default is depart.

## 3. SQLite schema (`database/database.py`)
`sessions(session_id PK, created_at, last_active)` ·
`messages(id, session_id, turn, role, text, intent, ts)` ·
`journey_state(session_id PK, slots_json, updated_at)` ·
`journey_history(id, session_id, journey_json, status['shown'|'closed'], ts)` ·
`tool_calls(id, session_id, turn, tool_name, args_json, status, result_json, latency_ms, ts)`.

## 4. Tools (L4), registered in `ToolRegistry`
| Tool | Args (required*) | Returns | Called when |
|---|---|---|---|
| `validate_departure_time` | time_min*, time_type | ok / value / error | a time is given or implied ("next bus" → now) |
| `validate_preference` | mode, optimise | ok / value / error | a mode or optimisation word is given |
| `find_routes` | source*, destination*, mode | route options (legs, transfers, ride_min, fare, intermediate stops) | frame complete |
| `find_trips` | options*, time_min*, time_type | timed itineraries | routes found; also for "first departure" when none |
| `compare_routes` | itineraries*, optimise, time_type | ranked list + reason | after trips (not for "next", which sorts by departure) |
| `resolve_stop` | name* | stop id/name/score | available for direct lookup (stop matching normally done in the extractor) |

`ToolRegistry.call` checks required arguments and types, rejects unexpected arguments, times the call, converts
exceptions into `ToolResult(ok=False, error=...)` and logs every call to `tool_calls`.

## 5. Intents and decision rules
| Intent | Typical cue | Decision |
|---|---|---|
| plan_journey | stops present, "travel / go / route" | merge → ask or search |
| provide_info | answer while `awaiting` is set | fill slot → ask or search |
| modify_journey | "change / what if / instead / update" | merge only the new value → re-search |
| next_departure | "next / earliest / soonest" | time = now → search, sort by departure, show 2 |
| alternatives | "alternatives / other routes / compare" | search, show 5 ranked |
| set_preference | mode/optimise words without stops | validate → re-search if complete |
| recall_journey | "last journey / what was my trip" | read state + journey_history |
| new_journey | "new journey / start over / reset" | archive + clear, ask source |
| greeting / help | "hi", "help", "which stops" | template |
| unsupported | "book / ticket / pay / live / delay / weather / cab" | refuse politely, keep context |
| out_of_scope | nothing matched, no entities | fallback + re-ask open slot |

Confidence = winning score / sum of positive scores (reported in transcripts).

## 6. Search algorithm
1. Direct: every route variant whose stop sequence contains source before destination.
2. One transfer: route A (source → X) plus a different route B (X → destination), for every stop X after the source on A.
3. Timetable: for each option, the next 2 trips leaving at/after the time (depart), or the last 2 trips arriving at/before it
   (arrive). A transfer needs at least 5 minutes of connection time.
4. Output validation: drop any itinerary where arrival ≤ departure, the duration doesn't match, the fare is negative or there are no legs.
5. Ranking: fastest = earliest arrival (arrive-by: latest departure, then shortest), cheapest = fare, fewest_transfers = transfers.

## 7. Error handling summary
| Case | Where detected | Response |
|---|---|---|
| Empty / too long / symbols only | `validate_user_input` | controlled message, nothing processed |
| Unknown place | extractor (`unknown_locations`) | "couldn't find a stop called X" + closest suggestion + stop list |
| Same source & destination | dialogue manager | rejected, previous value kept |
| Invalid time | `validate_time` / `validate_departure_time` tool | "X is not a valid time", context kept |
| Unsupported request | intent `unsupported` | refusal, context kept |
| No route (for mode) | `find_routes` → [] | says so; checks other modes and suggests "any mode" |
| No schedule | `find_trips` → [] | says so + first departure of the day |
| Tool exception | `ToolRegistry.call` | "the X service failed", logged as error, context kept |
| Any other exception | `ConversationManager.handle` | generic apology, logged |
