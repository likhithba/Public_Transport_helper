"""Frame-based dialogue manager + decision engine (owner: Member 2 - Likhith B A,
context-update logic with Member 3 - Nishtala Mythili).

Goal/action loop per turn
    1. merge newly extracted entities into the stored journey frame
    2. validate the frame (unknown stop, same source/destination, bad time)
    3. if a required slot is missing  -> ask for it (clarification)
    4. if the frame is complete        -> call tools (route -> schedule -> compare)
    5. validate tool output, build the response, persist state + history
"""
from __future__ import annotations

import copy
import difflib
from dataclasses import dataclass, field

from . import response_generator as RG
from . import validators as V
from .entity_extractor import Entities
from .intent_classifier import IntentResult

REQUIRED = ("source", "destination", "time")
SEARCH_INTENTS = {"plan_journey", "provide_info", "modify_journey", "next_departure",
                  "alternatives", "set_preference"}


@dataclass
class TurnOutcome:
    text: str
    state: dict
    action: str                      # what the decision engine did
    changes: list = field(default_factory=list)
    errors: list = field(default_factory=list)


class DialogueManager:
    def __init__(self, tools, memory, stop_names: dict[str, str]):
        self.tools = tools
        self.memory = memory
        self.names = stop_names

    # ------------------------------------------------------------ helpers
    def _call(self, sid, turn, name, **args):
        return self.tools.call(name, session_id=sid, turn=turn, **args)

    def _suggest(self, raw: str) -> str:
        names = list(self.names.values())
        close = difflib.get_close_matches(raw.title(), names, n=2, cutoff=0.5)
        hint = f" Did you mean {' or '.join('**' + c + '**' for c in close)}?" if close else ""
        return (f"I couldn't find a stop called **{raw}** in the demo network.{hint} "
                f"Supported stops: {RG.stop_list_text(sorted(names))}.")

    # ------------------------------------------------------------ slot merge
    def _merge(self, sid, turn, state: dict, ent: Entities, intent: str):
        """Apply entities to a COPY of the frame. Returns (new_state, changes, errors)."""
        new = copy.deepcopy(state)
        changes, errors = [], []

        src, dst = ent.source, ent.destination
        for stop in ent.unassigned_stops:  # single place without a cue word
            awaiting = state.get("awaiting")
            if awaiting == "source" and src is None:
                src = stop
            elif awaiting == "destination" and dst is None:
                dst = stop
            elif new["destination"] is None and dst is None:
                dst = stop
            elif new["source"] is None and src is None:
                src = stop
            elif dst is None:
                dst = stop  # "what about Whitefield?" -> new destination

        # unknown places are reported and NOT written into memory
        for raw in ent.unknown_locations:
            errors.append(self._suggest(raw))

        if src and dst and src == dst:  # user said e.g. "Majestic to Majestic"
            errors.append(RG.ERRORS["same_source_destination"].format(
                stop=self.names[src], slot="destination"))
            src = dst = None

        if src and src != new["source"]:
            new["source"] = src
            changes.append("source")
        if dst and dst != new["destination"]:
            new["destination"] = dst
            changes.append("destination")

        if new["source"] and new["source"] == new["destination"]:
            slot = "destination" if "destination" in changes else "source"
            errors.append(RG.ERRORS["same_source_destination"].format(
                stop=self.names[new["source"]], slot=slot))
            new[slot] = state[slot]  # roll back the conflicting update
            if new["source"] == new["destination"]:
                new[slot] = None
            changes = [c for c in changes if c != slot]

        if ent.time_error:
            errors.append(RG.ERRORS["invalid_time"].format(raw=ent.time_raw))
        elif ent.time_min is not None:
            ttype = ent.time_type or (state["time_type"] if intent == "modify_journey" else "depart")
            vt = self._call(sid, turn, "validate_departure_time", time_min=ent.time_min,
                            time_type=ttype)
            if vt.ok and vt.data["ok"]:
                new.update(time_min=ent.time_min, time_type=ttype, time_is_now=ent.time_is_now)
                changes.append("time")
            else:
                errors.append(RG.ERRORS["invalid_time"].format(raw=ent.time_raw))

        if ent.mode or ent.optimise:
            vp = self._call(sid, turn, "validate_preference", mode=ent.mode, optimise=ent.optimise)
            if vp.ok and vp.data["ok"]:
                for k, v in vp.data["value"].items():
                    if new[k] != v:
                        new[k] = v
                        changes.append(k)
        return new, changes, errors

    def _missing(self, state: dict) -> list[str]:
        miss = [s for s in ("source", "destination") if not state.get(s)]
        if state.get("time_min") is None:
            miss.append("time")
        return miss

    # ------------------------------------------------------------ search
    def _search(self, sid, turn, state: dict, intent: str):
        """route lookup -> schedule lookup -> comparison -> output validation."""
        r = self._call(sid, turn, "find_routes", source=state["source"],
                       destination=state["destination"], mode=state["mode"])
        if not r.ok:
            return None, RG.ERRORS["tool_failure"].format(tool="route lookup"), "tool_failure"
        options = r.data
        src_n, dst_n = self.names[state["source"]], self.names[state["destination"]]
        if not options:
            msg = f"There is no {state['mode']} route from **{src_n}** to **{dst_n}** in the demo network."
            if state["mode"] != "any":
                alt = self._call(sid, turn, "find_routes", source=state["source"],
                                 destination=state["destination"], mode="any")
                if alt.ok and alt.data:
                    msg += " Routes do exist with other modes - say *any mode* to see them."
            return None, msg, "no_route"

        s = self._call(sid, turn, "find_trips", options=options, time_min=state["time_min"],
                       time_type=state["time_type"])
        if not s.ok:
            return None, RG.ERRORS["tool_failure"].format(tool="schedule lookup"), "tool_failure"
        itineraries = [it for it in s.data if V.validate_itinerary(it).ok]  # output validation
        if not itineraries:
            when = RG.to_12h(state["time_min"])
            if state["time_type"] == "arrive":
                msg = (f"No scheduled service from **{src_n}** reaches **{dst_n}** by **{when}** "
                       f"in the demo timetable (services run roughly 5:00 AM - 11:00 PM).")
            else:
                msg = (f"No scheduled service leaves **{src_n}** for **{dst_n}** at or after **{when}** "
                       f"in the demo timetable (services run roughly 5:00 AM - 11:00 PM).")
            first = self._call(sid, turn, "find_trips", options=options, time_min=0, time_type="depart")
            if first.ok and first.data:
                f0 = min(first.data, key=lambda i: i["depart_min"])
                msg += f" The first departure of the day is at **{RG.to_12h(f0['depart_min'])}**."
            return None, msg, "no_schedule"

        if intent == "next_departure":
            ranked = sorted(itineraries, key=lambda i: (i["depart_min"], i["arrive_min"]))
            for k, it in enumerate(ranked, 1):
                it["rank"] = k
        else:
            c = self._call(sid, turn, "compare_routes", itineraries=itineraries,
                           optimise=state["optimise"], time_type=state["time_type"])
            if not c.ok:
                return None, RG.ERRORS["tool_failure"].format(tool="route comparison"), "tool_failure"
            ranked = c.data
        return ranked, None, "results"

    @staticmethod
    def _compact(ranked: list[dict], limit: int) -> list[dict]:
        return [{"routes": " + ".join(l["route_short"] for l in it["legs"]),
                 "depart_min": it["depart_min"], "arrive_min": it["arrive_min"],
                 "duration_min": it["duration_min"], "fare": it["fare"],
                 "transfers": it["transfers"]} for it in ranked[:limit]]

    # ------------------------------------------------------------ main entry
    def handle(self, sid: str, turn: int, ir: IntentResult, ent: Entities, state: dict) -> TurnOutcome:
        intent = ir.intent
        n = self.names

        if intent == "greeting":
            extra = (f" We were planning a trip {RG.describe_state(state, n)}."
                     if state.get("source") or state.get("destination") else "")
            return TurnOutcome("Hello! I can help you plan bus and metro journeys in the demo city network. "
                               "Try *Majestic to Electronic City at 8:30 am*." + extra, state, "greet")
        if intent == "help":
            return TurnOutcome(
                "I can find routes and timings between stops, remember your trip across messages, "
                "and let you change the source, destination, time or preferences (bus/metro, "
                "fastest/cheapest/fewest transfers). Supported stops: "
                + RG.stop_list_text(sorted(n.values())) + ".", state, "help")
        if intent == "unsupported":
            return TurnOutcome(
                "Sorry, I can't do that. I only plan journeys using a simulated timetable: I can't book "
                "tickets, take payments, or give live traffic, delay or weather information. "
                "Your current trip is still saved: " + RG.describe_state(state, n) + ".",
                state, "refuse_unsupported")
        if intent == "out_of_scope":
            q = RG.QUESTIONS.get(state.get("awaiting") or "", "")
            return TurnOutcome("Sorry, I didn't understand that. " + (q or
                               "Please tell me where you want to travel from and to, e.g. "
                               "*HSR Layout to Airport at 7 am*."), state, "fallback")
        if intent == "recall_journey":
            journeys = self.memory.get_journeys(sid, limit=3)
            current = RG.describe_state(state, n)
            txt = f"Your current trip: {current}."
            if journeys:
                txt += "\n\nMost recent journey I showed you: " + RG.summarise_journey(journeys[0]["journey"], n) + "."
            elif not (state.get("source") or state.get("destination")):
                txt = "We haven't planned a journey in this session yet."
            return TurnOutcome(txt, state, "recall")
        if intent == "new_journey":
            state = self.memory.reset_state(sid)
            if not ent.has_any():
                return TurnOutcome("Okay, I've cleared the previous trip (it's kept in your history). "
                                   + RG.QUESTIONS["source"], {**state, "awaiting": "source"}, "reset")
            intent = "plan_journey"

        # ---- slot-filling & search intents
        if intent == "next_departure" and ent.time_min is None:
            ent.time_min, ent.time_is_now, ent.time_type = V.current_minutes(), True, "depart"
            ent.time_raw = "now"
        new, changes, errors = self._merge(sid, turn, state, ent, intent)

        prefix = []
        if errors:
            prefix.extend(errors)
        ack = RG.change_ack(changes, new, n) if (changes and (state.get("source") or
                                                              state.get("destination"))) else ""
        if ack:
            prefix.append(ack)

        missing = self._missing(new)
        if errors and not changes:
            new["awaiting"] = missing[0] if missing else state.get("awaiting")
            return TurnOutcome("\n\n".join(prefix), new, "validation_error", changes, errors)
        if missing:
            new["awaiting"] = missing[0]
            got = RG.describe_state(new, n)
            lead = f"Got it: {got}. " if (changes and not ack) else ""
            return TurnOutcome("\n\n".join(prefix + [lead + RG.QUESTIONS[missing[0]]]).strip(),
                               new, f"ask_{missing[0]}", changes, errors)

        new["awaiting"] = None
        ranked, err_msg, action = self._search(sid, turn, new, intent)
        if ranked is None:
            new["last_results"] = []
            return TurnOutcome("\n\n".join(prefix + [err_msg, RG.DISCLAIMER]), new, action, changes, errors)

        limit = 5 if intent == "alternatives" else (2 if intent == "next_departure" else 3)
        trip = (f"**{n[new['source']]} → {n[new['destination']]}**, "
                f"{'arrive by' if new['time_type'] == 'arrive' else 'leaving at/after'} "
                f"{RG.to_12h(new['time_min'])}")
        if intent == "next_departure":
            header = f"Next available departures for {trip}:"
        elif intent == "alternatives":
            header = f"All {min(limit, len(ranked))} options I found for {trip}, ranked by {RG.OPT_LABEL[new['optimise']]}:"
        else:
            header = f"Here are the best options for {trip}:"
        body = RG.format_results(ranked, new, n, header, limit)
        first_dep = min(it["depart_min"] for it in ranked)
        if new["time_type"] == "depart" and first_dep - new["time_min"] > 60:
            body = (f"Note: there is no service close to {RG.to_12h(new['time_min'])}; the first "
                    f"available departure is at **{RG.to_12h(first_dep)}**.\n\n") + body
        new["last_results"] = self._compact(ranked, limit)
        self.memory.add_journey(sid, new, status="shown")
        return TurnOutcome("\n\n".join(prefix + [body, RG.DISCLAIMER]), new, "results", changes, errors)
