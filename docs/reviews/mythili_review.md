# Cross-Module Review

- Reviewer: Nishtala Mythili (2025AB05082)
- Modules reviewed: `src/route_service.py`, `src/schedule_service.py`
- Module owner: Keshav Kumar Kashyap
- Date: 2026-12-08 (findings re-verified 2026-12-09 against `main` @ 49bbc42)

## 1. What the modules do

`route_service.py` loads the four synthetic CSVs once into lookup structures
(`TransportData`), resolves a typed place name to a stop id (exact alias match, then a
`difflib` fuzzy match), and finds journeys between two stops. `find_routes` collects every
direct ride on a single route plus every one-transfer combination, annotates each option
with total ride time and fare, de-duplicates and returns the best eight.
`compare_routes` ranks already-timed itineraries by the user's preference and writes a
one-line justification onto the winner.

`schedule_service.py` adds the clock. It indexes `trips.csv` into sorted start times per
route, converts a route option into concrete timed itineraries (`_timed`), chains
transfers while respecting a 5-minute minimum connection, and `find_trips` filters either
forwards from a departure time or backwards from an arrival deadline.

The split is clean: routes answer "is there a way", schedules answer "when", and neither
touches memory or the dialogue layer. That made my own module easy to work against - all
I needed from this side was `TransportData.stop_names` for `build_llm_context`.

## 2. Inputs and outputs checked

- `TransportData.__init__` - alias map construction, `route_seq` ordering
- `RouteService.resolve_stop`, `_segment`, `find_routes`, `_dedupe`, `compare_routes`
- `ScheduleService.departures`, `next_departure_at`, `_timed`, `find_trips`
  (both `depart` and `arrive` branches)

## 3. Issues found

| # | Location | Finding | Severity |
|---|---|---|---|
| 1 | `route_service.py:165` (`compare_routes`, `cheapest`) | For an "arrive by" request the `cheapest` and `fewest_transfers` keys tie-break on `arrive_min` **ascending**, so among equal-fare options they pick the earliest arrival instead of the latest departure. The same class of bug was already fixed for `fastest` (line 161) but not for the other two keys. | Medium |
| 2 | `route_service.py:132-133` (`find_routes`) | `s1 = self._segment(r1, source, x)` sits inside the `for r2` loop although it does not depend on `r2`, so the first leg is recomputed once per candidate second route. | Low (efficiency) |
| 3 | `route_service.py:171-182` (`compare_routes`) | A `@staticmethod` that mutates its argument: it writes `rank` into the caller's dicts and leaves a stale `reason` on the previous winner when it is called again with a different `optimise`. | Low (latent) |
| 4 | `route_service.py:88-89` (`_segment`) | Uses `ids.index(src)`, which silently takes the **first** occurrence. Correct only because no route in the dataset visits a stop twice; a circular or loop route would be mis-segmented with no error. | Low (latent) |
| 5 | `route_service.py:46-48` (`TransportData`) | Alias collisions overwrite silently (`alias_to_stop[alias] = sid`), so a duplicated alias in `stops.csv` would make one stop unreachable by name with no warning. No collision exists today. | Low (latent) |
| 6 | `schedule_service.py:30` (`next_departure_at`) | Rebuilds `[d for d, _ in deps]` (O(n)) on every call purely to feed an O(log n) `bisect`, and `departures()` rebuilds the offset list each time it is called. The bisect buys nothing. | Low (efficiency) |
| 7 | `schedule_service.py:74-79` (`find_trips`, arrive branch) | Unlike the `depart` branch there is no early exit: `_timed` is computed for every departure of the day before `timed[-per_option:]` throws nearly all of them away. | Low (efficiency) |

### Evidence for finding 1 (the one that affects answers)

"HSR Layout to Whitefield, arrive by 6 pm", `optimise=cheapest`. Two itineraries share the
cheapest fare of Rs 30:

```
departs 16:50  arrives 17:40  transfers 1
departs 16:30  arrives 17:25  transfers 1
compare_routes(..., "cheapest", time_type="arrive") picks  departs 16:30
```

Both cost the same and both arrive before the 18:00 deadline, but the user is sent to a
stop 20 minutes earlier than necessary. `optimise=fastest` on the same input correctly
picks the 16:50 departure, so the two preferences disagree about the same journey.

Suggested fix - give the non-`fastest` keys the same time-type awareness:

```python
late_first = -i["depart_min"] if time_type == "arrive" else i["arrive_min"]
"cheapest":         lambda i: (i["fare"], late_first(i)),
"fewest_transfers": lambda i: (i["transfers"], late_first(i)),
```

### Evidence for finding 2 (measured)

Counting `_segment` calls over all 380 ordered stop pairs:

| | `_segment` calls |
|---|---:|
| current code | 112,576 |
| with `s1` hoisted out of the `for r2` loop | 63,004 |

44% of the work is redundant. It is not user-visible today (30 `find_routes` calls run in
about 5 ms on the synthetic 20-stop network), but the transfer search is the one part of
the system that grows with routes x stops x routes, so it is the first thing that would
hurt on a realistic network.

### Evidence for finding 3

```
compare_routes(its, "fastest")   -> winner gets reason "earliest arrival (09:22)"
compare_routes(its, "cheapest")  -> new winner gets reason "lowest fare (Rs 32)"
itineraries carrying a 'reason' key afterwards: 2 of 13
```

The old winner keeps its obsolete justification. This is **not** user-visible today,
because `response_generator.format_results` only reads `ranked[0]["reason"]` and position
0 is always rewritten. It would become visible the moment a per-option reason is shown
(for example in "show alternatives"). Returning copies, or clearing `reason` on every
itinerary before setting the new one, would close it.

## 4. Tests and manual checks performed

- `python -m pytest tests/test_routes.py tests/test_schedules.py -q` -> **17 passed**
- `python -m pytest -q` (whole suite, after my own change, rebased onto the merged
  `ramesh/nlu-evaluation` work) -> **118 passed**
- Wrote a throwaway probe script to confirm each finding against the real services rather
  than by reading: counted `_segment` calls with a wrapped method, re-ran
  `compare_routes` twice on one list to observe the stale `reason`, enumerated equal-fare
  arrive-by options, and scanned the dataset for repeated stops on a route and for
  duplicated aliases (findings 4 and 5 are latent - neither occurs in the committed CSVs).
- Checked `response_generator.py` before rating finding 3, to avoid reporting a
  user-visible bug that is not one.

## 5. Suggested improvements

1. Make `cheapest` and `fewest_transfers` time-type aware (finding 1) and add a
   regression test asserting the latest equal-fare departure wins for "arrive by".
2. Hoist the `s1 = self._segment(r1, source, x)` call out of the `for r2` loop.
3. Have `compare_routes` work on copies, or reset `reason` across all itineraries.
4. Document the "no stop appears twice on a route" assumption in `_segment`, or use a
   position scan that handles repeats.
5. Warn (or raise) on duplicate aliases while building `alias_to_stop`.
6. Cache the departure-minute lists per `(route_id, offset)` so `bisect` is actually
   worth using, and break out of the arrive-by loop once the deadline is passed.

No changes were made to `src/route_service.py` or `src/schedule_service.py` - they are
Keshav's files. Findings 1 and 2 are the two I would fix first; the rest are latent or
cosmetic. Shared with the owner for his decision. Neither file was changed by the NLU merge
(PR #2), and all seven findings still reproduce against `main` @ 49bbc42.
