"""Rule-based entity extraction (owner: Member 4 - Ramesh Chaudhary).

Extracts, from a single user utterance:
  * stop mentions (exact alias or fuzzy/typo match) and their role
    (source / destination) using cue words like 'from', 'to', 'destination'
  * unknown place names that follow a location cue but match no stop
  * a time expression (+ whether it is a departure or arrival time)
  * travel preferences: mode (bus/metro/any) and optimisation goal
The extractor never decides what to DO - that is the dialogue manager's job.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Optional

from . import validators as V

SOURCE_CUES = {"from", "source", "origin", "starting", "start", "leaving", "board", "boarding"}
DEST_CUES = {"to", "destination", "towards", "till", "until", "reach", "reaching", "into"}
# words that commonly follow 'to' but are not places ("want to travel")
NON_PLACE_WORDS = {
    "travel", "go", "get", "reach", "know", "see", "leave", "change", "take", "the", "a",
    "an", "me", "my", "find", "check", "catch", "start", "plan", "be", "do", "make", "use",
    "show", "book", "metro", "bus", "work", "office", "home", "it", "there", "here", "switch",
    "arrive", "depart", "come", "visit", "board", "head", "move", "set", "update", "now",
    "tomorrow", "today", "morning", "evening", "night", "pm", "am", "and", "then", "at", "by",
    "cheapest", "fastest", "option", "options", "something", "somewhere", "is", "are",
}
COMMON_WORDS = NON_PLACE_WORDS | {
    "want", "need", "would", "like", "please", "what", "when", "which", "where", "next",
    "available", "route", "routes", "journey", "trip", "if", "i", "from", "to", "show",
    "leave", "leaving", "time", "with", "via", "fewest", "transfers", "cheap", "fast",
    "about", "instead", "other", "alternative", "alternatives", "last", "previous", "new",
    "hello", "thanks", "thank", "you", "can", "how", "much", "does", "cost", "fare",
}

_T_12H = r"\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)"
_T_24H = r"\d{1,2}[:.]\d{2}"


@dataclass
class Entities:
    source: Optional[str] = None          # stop_id
    destination: Optional[str] = None     # stop_id
    unassigned_stops: list = field(default_factory=list)
    unknown_locations: list = field(default_factory=list)
    fuzzy_matches: dict = field(default_factory=dict)   # typed text -> stop name
    time_min: Optional[int] = None
    time_raw: Optional[str] = None
    time_error: Optional[str] = None
    time_type: Optional[str] = None       # 'depart' | 'arrive' | None (not stated)
    time_is_now: bool = False
    mode: Optional[str] = None
    optimise: Optional[str] = None

    def has_location(self) -> bool:
        return bool(self.source or self.destination or self.unassigned_stops)

    def has_any(self) -> bool:
        return bool(self.has_location() or self.unknown_locations or self.time_raw
                    or self.mode or self.optimise)

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v not in (None, [], {}, False)}


def normalise(text: str) -> str:
    t = text.lower().strip()
    t = t.replace("-", " ").replace("’", "'")
    t = re.sub(r"[^a-z0-9:.' ]", " ", t)
    t = re.sub(r"(?<![0-9])\.|\.(?![0-9])", " ", t.replace("a.m.", "am").replace("p.m.", "pm"))
    return re.sub(r"\s+", " ", t).strip()


class EntityExtractor:
    def __init__(self, alias_to_stop: dict[str, str], stop_names: dict[str, str]):
        self.alias_to_stop = alias_to_stop
        self.stop_names = stop_names
        self.aliases_by_len = sorted(alias_to_stop, key=len, reverse=True)

    # ------------------------------------------------------------ locations
    def _find_stops(self, t: str) -> list[tuple[int, int, str, str]]:
        """Return (start, end, stop_id, matched_text) spans, longest alias first."""
        taken: list[tuple[int, int]] = []
        found = []
        for alias in self.aliases_by_len:
            for m in re.finditer(rf"\b{re.escape(alias)}\b", t):
                if any(m.start() < e and m.end() > s for s, e in taken):
                    continue
                taken.append((m.start(), m.end()))
                found.append((m.start(), m.end(), self.alias_to_stop[alias], alias))
        # fuzzy pass over remaining 1-3 word windows (typos like 'whitfeild')
        tokens = [(m.start(), m.end(), m.group()) for m in re.finditer(r"[a-z]+", t)]
        for n in (3, 2, 1):
            for i in range(len(tokens) - n + 1):
                s, e = tokens[i][0], tokens[i + n - 1][1]
                if any(s < te and e > ts for ts, te in taken):
                    continue
                phrase = t[s:e]
                words = phrase.split()
                if len(phrase) < 5 or all(w in COMMON_WORDS for w in words) or words[0] in COMMON_WORDS:
                    continue
                close = difflib.get_close_matches(phrase, self.aliases_by_len, n=1, cutoff=0.82)
                if close:
                    taken.append((s, e))
                    found.append((s, e, self.alias_to_stop[close[0]], phrase))
        return sorted(found)

    @staticmethod
    def _role(t: str, start: int) -> Optional[str]:
        before = t[:start].split()[-4:]
        if not before:
            return None
        if before[-1] == "from":
            return "source"
        if before[-1] in DEST_CUES and not ({"source", "origin", "starting"} & set(before)):
            return "destination"
        if {"source", "origin", "starting", "start"} & set(before):
            return "source"
        if "destination" in before or (before[-1] == "to"):
            return "destination"
        if before[-1] in SOURCE_CUES:
            return "source"
        return None

    def _unknown_places(self, t: str, spans) -> list[str]:
        unknown = []
        for m in re.finditer(r"\b(from|to|towards|destination|reach)\s+([a-z][a-z ]{1,30})", t):
            start = m.start(2)
            if any(s <= start < e for s, e, _, _ in spans):
                continue
            words = []
            for w in m.group(2).split():
                if w in COMMON_WORDS or w in SOURCE_CUES or w in DEST_CUES:
                    break
                words.append(w)
                if len(words) == 3:
                    break
            if not words:
                continue
            first = m.group(2).split()[0]
            if first in NON_PLACE_WORDS:
                continue
            unknown.append(" ".join(words))
        return unknown

    # ------------------------------------------------------------ time
    def _extract_time(self, t: str, e: Entities) -> None:
        m = re.search(r"\bin\s+(\d{1,3})\s*(?:min|mins|minutes)\b", t)
        if m:
            e.time_min = min(V.current_minutes() + int(m.group(1)), 23 * 60 + 59)
            e.time_raw = m.group(0)
        elif re.search(r"\bin an hour\b", t):
            e.time_min = min(V.current_minutes() + 60, 23 * 60 + 59)
            e.time_raw = "in an hour"
        else:
            patterns = [rf"\b({_T_12H})", rf"\b({_T_24H})\b",
                        r"\b(?:at|by|around|after|before)\s+(\d{1,2})\b(?!\s*(?:min|stops|km|rs|rupees))",
                        r"\b(right now|now|noon|midnight)\b"]
            for p in patterns:
                m = re.search(p, t)
                if m:
                    raw = m.group(1)
                    r = V.validate_time(raw)
                    e.time_raw = raw
                    if r.ok:
                        e.time_min = r.value
                        e.time_is_now = bool(r.details.get("is_now"))
                    else:
                        e.time_error = r.error
                    break
        if e.time_raw is None:
            return
        prev = t[:t.find(e.time_raw)].split()[-1:] if e.time_raw in t else []
        if prev and prev[0] in {"by", "before"} or re.search(
                r"\b(arrive|arriving|arrival|be there|get there|reach by|reach there)\b", t):
            e.time_type = "arrive"
        elif re.search(r"\b(leave|leaving|depart|departing|departure|start|starting|after)\b", t) \
                or e.time_is_now:
            e.time_type = "depart"

    # ------------------------------------------------------------ preferences
    @staticmethod
    def _extract_prefs(t: str, e: Entities) -> None:
        if re.search(r"\b(no|avoid|not|without)\s+(the\s+)?metro\b", t):
            e.mode = "bus"
        elif re.search(r"\b(no|avoid|not|without)\s+(a\s+|the\s+)?bus(es)?\b", t):
            e.mode = "metro"
        elif re.search(r"\b(any mode|either mode|any transport|doesn'?t matter|bus or metro|metro or bus|both modes)\b", t):
            e.mode = "any"
        elif re.search(r"\b(metro|train|namma metro)\b", t):
            e.mode = "metro"
        elif re.search(r"\bbus(es)?\b(?!\s+(station|stand)\b)", t):
            e.mode = "bus"

        if re.search(r"\b(cheapest|cheaper|cheap|low(est)? fare|budget|least expensive|lowest cost)\b", t):
            e.optimise = "cheapest"
        elif re.search(r"\b(fewest|least|minimum|fewer|less|no)\s+(transfers?|changes?)\b"
                       r"|\bdirect\b|\bwithout (changing|a transfer)\b", t):
            e.optimise = "fewest_transfers"
        elif re.search(r"\b(fastest|quickest|quick|shortest|faster)\b", t):
            e.optimise = "fastest"

    # ------------------------------------------------------------ main
    def extract(self, text: str, awaiting: Optional[str] = None) -> Entities:
        t = normalise(text)
        e = Entities()
        spans = self._find_stops(t)
        for s, end, sid, matched in spans:
            if matched not in self.alias_to_stop:
                e.fuzzy_matches[matched] = self.stop_names[sid]
            role = self._role(t, s)
            if role == "source" and e.source is None:
                e.source = sid
            elif role == "destination" and e.destination is None:
                e.destination = sid
            else:
                e.unassigned_stops.append(sid)
        # "Majestic to Whitefield" -> second stop already has role; first unassigned is source
        if e.unassigned_stops:
            if e.source is None and e.destination is not None:
                e.source = e.unassigned_stops.pop(0)
            elif e.destination is None and e.source is not None:
                e.destination = e.unassigned_stops.pop(0)
            elif e.source is None and e.destination is None and len(e.unassigned_stops) >= 2:
                e.source, e.destination = e.unassigned_stops[0], e.unassigned_stops[1]
                e.unassigned_stops = e.unassigned_stops[2:]
            elif len(e.unassigned_stops) == 1 and awaiting in ("source", "destination"):
                if awaiting == "source" and e.source is None:
                    e.source = e.unassigned_stops.pop(0)
                elif awaiting == "destination" and e.destination is None:
                    e.destination = e.unassigned_stops.pop(0)
        e.unknown_locations = self._unknown_places(t, spans)
        self._extract_time(t, e)
        self._extract_prefs(t, e)
        return e
