# Memory inspection (real inspector output)

Produced by `scripts/inspect_memory.py` against the SQLite memory that
`scripts/run_evidence.py` wrote while executing the documented test cases T01-T10.
Nothing below is hand-edited.

Commands run:

```
python scripts/run_evidence.py
python scripts/inspect_memory.py --db evidence/evidence_memory.db --list
python scripts/inspect_memory.py --db evidence/evidence_memory.db --session evidence-t05
```

Session `evidence-t05` is the persistence test (UC5): the journey is planned, the
application is restarted, the journey is recalled from SQLite and then closed by
"start a new journey". The inspection shows the evidence for that:

* the journey history holds the same HSR Layout -> Whitefield frame twice, once `shown`
  and once `closed`, which is the archive written by `reset_state`;
* the working-memory frame is empty afterwards except for `awaiting = source`, i.e. the
  assistant is asking where the next trip starts;
* the four tool calls from turn 1 are still auditable after the restart.

`llm_calls` is empty here because `run_evidence.py` runs in rules mode (no NVIDIA API
key is needed to reproduce the evidence).

---

## Command: `--list`

# Memory inspection - `evidence/evidence_memory.db`

## Sessions

| Session | Created | Last active | Turns | Journeys | Tool calls | LLM calls |
|---|---|---|---:|---:|---:|---:|
| `evidence-t01` | 2026-12-09T12:05:14 | 2026-12-09T12:05:14 | 1 | 1 | 5 | 0 |
| `evidence-t02` | 2026-12-09T12:05:14 | 2026-12-09T12:05:14 | 3 | 1 | 4 | 0 |
| `evidence-t03` | 2026-12-09T12:05:14 | 2026-12-09T12:05:14 | 4 | 3 | 11 | 0 |
| `evidence-t04` | 2026-12-09T12:05:14 | 2026-12-09T12:05:14 | 3 | 2 | 11 | 0 |
| `evidence-t05` | 2026-12-09T12:05:14 | 2026-12-09T12:05:14 | 3 | 2 | 4 | 0 |
| `evidence-t06` | 2026-12-09T12:05:14 | 2026-12-09T12:05:14 | 2 | 0 | 1 | 0 |
| `evidence-t07` | 2026-12-09T12:05:14 | 2026-12-09T12:05:14 | 3 | 1 | 4 | 0 |
| `evidence-t08` | 2026-12-09T12:05:14 | 2026-12-09T12:05:14 | 1 | 0 | 4 | 0 |
| `evidence-t09` | 2026-12-09T12:05:14 | 2026-12-09T12:05:14 | 1 | 0 | 4 | 0 |
| `evidence-t10` | 2026-12-09T12:05:14 | 2026-12-09T12:05:14 | 3 | 0 | 0 | 0 |

10 session(s).


---

## Command: `--session evidence-t05`

# Memory inspection - `evidence/evidence_memory.db`

## Session `evidence-t05`

- Created: 2026-12-09T12:05:14
- Last active: 2026-12-09T12:05:14
- Turns: 3 (6 messages)
- Journeys recorded: 2
- Tool calls: 4 (0 error(s))
- LLM calls: 0 (0 failed, 0 fell back to rules)
- Median LLM latency: n/a ms

### Current journey state (working memory)

| Slot | Stored value |
|---|---|
| source | - |
| destination | - |
| time | - (depart) |
| mode | any |
| optimise | fastest |
| awaiting | source |
| last results | 0 itinerary summary/ies |

### Messages (most recent last)

| Turn | Role | Intent | Text |
|---:|---|---|---|
| 1 | user | plan_journey | HSR Layout to Whitefield, arrive by 6 pm |
| 1 | assistant | plan_journey | Here are the best options for **HSR Layout → Whitefield**, arrive by 6:00 PM: **1.** Bus **B104** HSR Layout 4:50 PM → M... |
| 2 | user | recall_journey | what was my last journey? |
| 2 | assistant | recall_journey | Your current trip: from **HSR Layout**, to **Whitefield**, arrive by **6:00 PM**. Most recent journey I showed you: from... |
| 3 | user | new_journey | start a new journey |
| 3 | assistant | new_journey | Okay, I've cleared the previous trip (it's kept in your history). Where are you starting from? |

### Journey history (episodic memory)

| # | Source | Destination | Time | Mode | Status | Recorded |
|---:|---|---|---|---|---|---|
| 1 | HSR Layout | Whitefield | 6:00 PM | any | shown | 2026-12-09T12:05:14 |
| 2 | HSR Layout | Whitefield | 6:00 PM | any | closed | 2026-12-09T12:05:14 |

### Tool calls (L4 audit)

| Turn | Tool | Status | Latency (ms) |
|---:|---|---|---:|
| 1 | validate_departure_time | ok | 0.00 |
| 1 | find_routes | ok | 0.17 |
| 1 | find_trips | ok | 1.12 |
| 1 | compare_routes | ok | 0.01 |

### LLM calls

None (the assistant ran in rules mode).

