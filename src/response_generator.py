"""Controlled response generation (L1-L3) (owner: Member 2 - Likhith B A).

Every sentence is built from templates filled ONLY with application state
and tool output, so the assistant can never invent a bus number, time or
fare that is not in the synthetic dataset.
"""
from __future__ import annotations

from typing import Optional

from .validators import to_12h

DISCLAIMER = "_Demo data: simulated timetable, not live BMTC / Namma Metro information._"

MODE_LABEL = {"bus": "Bus", "metro": "Metro"}
OPT_LABEL = {"fastest": "fastest arrival", "cheapest": "lowest fare",
             "fewest_transfers": "fewest transfers"}

QUESTIONS = {
    "source": "Where are you starting from?",
    "destination": "Where would you like to go?",
    "time": ("When do you want to travel? You can say **now**, a departure time like "
             "**leave at 9 am**, or an arrival time like **arrive by 6 pm**."),
}

ERRORS = {
    "empty_input": "I didn't receive any text. Please type your journey, e.g. *Majestic to Whitefield at 9 am*.",
    "too_long": "That message is too long for me to process. Please keep it under 300 characters.",
    "no_meaningful_content": "I couldn't read that. Please type a journey request, e.g. *Majestic to Whitefield*.",
    "invalid_time": "**{raw}** is not a valid time. Please use a format like *9 am*, *9:30 pm* or *21:15*.",
    "same_source_destination": "Your source and destination are both **{stop}**. Please choose a different {slot}.",
    "tool_failure": ("Sorry, the {tool} service failed while processing your request, so I can't show "
                     "trips right now. Your trip details are saved; please try again."),
}


def stop_list_text(names: list[str]) -> str:
    return ", ".join(names)


def describe_state(state: dict, names: dict) -> str:
    parts = []
    if state.get("source"):
        parts.append(f"from **{names[state['source']]}**")
    if state.get("destination"):
        parts.append(f"to **{names[state['destination']]}**")
    if state.get("time_min") is not None:
        verb = "arrive by" if state.get("time_type") == "arrive" else "leave at"
        now = " (now)" if state.get("time_is_now") else ""
        parts.append(f"{verb} **{to_12h(state['time_min'])}**{now}")
    if state.get("mode") and state["mode"] != "any":
        parts.append(f"{state['mode']} only")
    if state.get("optimise") and state["optimise"] != "fastest":
        parts.append(f"prefer {OPT_LABEL[state['optimise']]}")
    return ", ".join(parts) if parts else "no journey details yet"


def change_ack(changes: list[str], state: dict, names: dict) -> str:
    if not changes:
        return ""
    labels = {"source": "source", "destination": "destination", "time": "time",
              "mode": "transport mode", "optimise": "preference"}
    changed = ", ".join(labels[c] for c in changes)
    return f"Updated {changed}. Current trip: {describe_state(state, names)}."


def format_itinerary(it: dict, names: dict, idx: Optional[int] = None) -> str:
    head = f"**{idx}.** " if idx is not None else ""
    segs = []
    for n, leg in enumerate(it["legs"]):
        mode = MODE_LABEL[leg["mode"]]
        seg = (f"{mode} **{leg['route_short']}** {names[leg['from_stop']]} "
               f"{to_12h(leg['depart_min'])} → {names[leg['to_stop']]} {to_12h(leg['arrive_min'])}")
        if n > 0:
            wait = leg["depart_min"] - it["legs"][n - 1]["arrive_min"]
            seg = f"change ({wait} min wait) → " + seg
        segs.append(seg)
    transfers = "direct" if it["transfers"] == 0 else f"{it['transfers']} transfer"
    line = (f"{head}{' '.join(segs)}  \n"
            f"   ⏱ {it['duration_min']} min · ₹{it['fare']} (est.) · {transfers}")
    via = [s for leg in it["legs"] for s in leg["intermediate_stops"]]
    if via:
        line += f" · via {', '.join(via)}"
    return line


def format_results(ranked: list[dict], state: dict, names: dict, header: str,
                   limit: int = 3) -> str:
    lines = [header]
    for i, it in enumerate(ranked[:limit], 1):
        lines.append(format_itinerary(it, names, i))
    if ranked and ranked[0].get("reason"):
        lines.append(f"Option 1 is ranked first for {OPT_LABEL[state['optimise']]}: "
                     f"{ranked[0]['reason']}.")
    lines.append("You can ask for *alternatives*, *the next bus*, change the time "
                 "(*what if I leave at 9?*) or the destination.")
    return "\n\n".join(lines)


def summarise_journey(j: dict, names: dict) -> str:
    desc = describe_state(j, names)
    res = j.get("last_results") or []
    if res:
        r = res[0]
        desc += (f". Best option shown: {r['routes']} departing {to_12h(r['depart_min'])}, "
                 f"arriving {to_12h(r['arrive_min'])}, ₹{r['fare']}")
    return desc
