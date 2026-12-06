"""Input / tool-argument validation (owner: Member 4 - Ramesh Chaudhary).

Each validator returns a ValidationResult instead of raising, so the dialogue
manager can turn a failure into a helpful clarification message.
Several of these are also registered as callable tools (see tool_registry).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

MAX_INPUT_CHARS = 300
VALID_MODES = {"bus", "metro", "any"}
VALID_OPTIMISE = {"fastest", "cheapest", "fewest_transfers"}


@dataclass
class ValidationResult:
    ok: bool
    value: Any = None
    error: Optional[str] = None
    details: dict = field(default_factory=dict)


# ---------------------------------------------------------------- time helpers
def minutes_to_hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def hhmm_to_minutes(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def to_12h(m: int) -> str:
    h, mm = divmod(m, 60)
    suffix = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return f"{h12}:{mm:02d} {suffix}"


def current_minutes() -> int:
    """'Now' in minutes since midnight.

    If TRANSPORT_DEMO_NOW=HH:MM is set, that fixed demo clock is used so that
    'next bus' answers are reproducible in tests and recorded evidence.
    """
    demo = os.getenv("TRANSPORT_DEMO_NOW", "").strip()
    if demo:
        r = validate_time(demo, allow_now=False)
        if r.ok:
            return r.value
    now = datetime.now()
    return now.hour * 60 + now.minute


# ---------------------------------------------------------------- validators
def validate_user_input(text: Optional[str]) -> ValidationResult:
    if text is None or not text.strip():
        return ValidationResult(False, error="empty_input")
    if len(text) > MAX_INPUT_CHARS:
        return ValidationResult(False, error="too_long",
                                details={"max": MAX_INPUT_CHARS, "got": len(text)})
    if not re.search(r"[a-zA-Z0-9]", text):
        return ValidationResult(False, error="no_meaningful_content")
    return ValidationResult(True, value=text.strip())


_TIME_12H = re.compile(r"^(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)$")
_TIME_24H = re.compile(r"^(\d{1,2})[:.](\d{2})$")
_TIME_BARE = re.compile(r"^(\d{1,2})$")


def validate_time(text: str, allow_now: bool = True) -> ValidationResult:
    """Parse a user time expression into minutes since midnight.

    Accepts: 'now', 'noon', 'midnight', '9 am', '9:30pm', '21:15', '9'.
    Rejects impossible values such as '25:70' or '13 pm'.
    """
    if text is None:
        return ValidationResult(False, error="missing_time")
    t = text.strip().lower().replace("  ", " ")
    if t in {"now", "right now", "asap", "immediately"} and allow_now:
        return ValidationResult(True, value=current_minutes(), details={"is_now": True})
    if t == "noon":
        return ValidationResult(True, value=12 * 60)
    if t == "midnight":
        return ValidationResult(True, value=0)

    m = _TIME_12H.match(t)
    if m:
        h, mm, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)[0]
        if not (1 <= h <= 12) or not (0 <= mm <= 59):
            return ValidationResult(False, error="invalid_time", details={"raw": text})
        h = h % 12 + (12 if ap == "p" else 0)
        return ValidationResult(True, value=h * 60 + mm)

    m = _TIME_24H.match(t)
    if m:
        h, mm = int(m.group(1)), int(m.group(2))
        if not (0 <= h <= 23) or not (0 <= mm <= 59):
            return ValidationResult(False, error="invalid_time", details={"raw": text})
        return ValidationResult(True, value=h * 60 + mm)

    m = _TIME_BARE.match(t)
    if m:
        h = int(m.group(1))
        if not (0 <= h <= 23):
            return ValidationResult(False, error="invalid_time", details={"raw": text})
        # bare hour 1-6 is assumed PM (e.g. "at 5" -> 17:00) - documented heuristic
        if 1 <= h <= 6:
            h += 12
        return ValidationResult(True, value=h * 60, details={"assumed": True})

    return ValidationResult(False, error="invalid_time", details={"raw": text})


def validate_preference(mode: Optional[str] = None,
                        optimise: Optional[str] = None) -> ValidationResult:
    """Check travel preferences against the supported values."""
    out = {}
    if mode is not None:
        if mode not in VALID_MODES:
            return ValidationResult(False, error="invalid_mode",
                                    details={"allowed": sorted(VALID_MODES), "got": mode})
        out["mode"] = mode
    if optimise is not None:
        if optimise not in VALID_OPTIMISE:
            return ValidationResult(False, error="invalid_optimise",
                                    details={"allowed": sorted(VALID_OPTIMISE), "got": optimise})
        out["optimise"] = optimise
    return ValidationResult(True, value=out)


def validate_departure_time(minutes: Optional[int], time_type: str = "depart") -> ValidationResult:
    """Tool-level check of a resolved journey time (range + type)."""
    if minutes is None:
        return ValidationResult(False, error="missing_time")
    if not isinstance(minutes, int) or not (0 <= minutes < 24 * 60):
        return ValidationResult(False, error="invalid_time", details={"raw": minutes})
    if time_type not in {"depart", "arrive"}:
        return ValidationResult(False, error="invalid_time_type", details={"got": time_type})
    return ValidationResult(True, value={"minutes": minutes, "time_type": time_type})


def validate_journey(source: Optional[str], destination: Optional[str]) -> ValidationResult:
    if not source:
        return ValidationResult(False, error="missing_source")
    if not destination:
        return ValidationResult(False, error="missing_destination")
    if source == destination:
        return ValidationResult(False, error="same_source_destination",
                                details={"stop": source})
    return ValidationResult(True, value={"source": source, "destination": destination})


def validate_itinerary(it: dict) -> ValidationResult:
    """Output validation: an itinerary must be internally consistent before
    it is shown to the user (guards against tool bugs producing nonsense)."""
    required = ("legs", "depart_min", "arrive_min", "duration_min", "fare", "transfers")
    for k in required:
        if k not in it:
            return ValidationResult(False, error="missing_field", details={"field": k})
    if it["arrive_min"] <= it["depart_min"]:
        return ValidationResult(False, error="arrival_before_departure")
    if it["duration_min"] != it["arrive_min"] - it["depart_min"]:
        return ValidationResult(False, error="duration_mismatch")
    if it["fare"] < 0 or not it["legs"]:
        return ValidationResult(False, error="bad_fare_or_legs")
    return ValidationResult(True, value=it)
