"""Rule-based intent classifier (owner: Member 4 - Ramesh Chaudhary).

Each intent has weighted regex cues. The intent with the highest score wins;
entities found by the extractor add evidence. Returning a confidence lets
the dialogue manager fall back to a clarification when nothing matches.

Explainable and deterministic by design (no external model / API).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .entity_extractor import Entities, normalise

INTENT_RULES: dict[str, list[tuple[str, float]]] = {
    "new_journey": [(r"\b((new|fresh) (journey|trip|search)|start (a )?(new|fresh) (journey|trip)|start over|start again|reset|clear (it|everything|the trip)|plan another|another journey|forget (it|this))\b", 3.0)],
    "recall_journey": [(r"\b(last|previous|earlier|old) (journey|trip|search|route)\b", 3.0),
                       (r"\bwhat (was|is) my (journey|trip|destination|source|plan)\b", 3.0),
                       (r"\b(remind me|where was i going|what did i (ask|search)|my trip so far|current (journey|trip)|journey details|what do you (know|remember))\b", 2.5),
                       (r"\bhistory\b", 2.0)],
    "modify_journey": [(r"\b(change|update|modify|switch|replace|make it|instead|actually)\b", 2.0),
                       (r"\bwhat if\b", 2.0),
                       (r"\b(go|going) to .* instead\b", 1.0)],
    "alternatives": [(r"\b(alternatives?|other (options?|routes?|ways?)|another (route|option|way)|more options|compare|any other)\b", 3.0)],
    "next_departure": [(r"\b(next|earliest|soonest|first available|next available)\b", 2.5),
                       (r"\bwhen (is|does) the (next|bus|metro)\b", 2.5)],
    "set_preference": [(r"\b(prefer|preference|only|i like)\b", 1.0)],
    "plan_journey": [(r"\b(travel|go|get|going|reach|commute|journey|trip|route|way)\b", 1.0),
                     (r"\bhow (do|can) i (get|go|reach)\b", 2.0),
                     (r"\b(bus|metro) (from|to)\b", 1.5)],
    "greeting": [(r"^(hi|hello|hey|namaste|good (morning|afternoon|evening))\b", 2.0),
                 (r"\b(thanks|thank you|bye|goodbye)\b", 2.0)],
    "help": [(r"\b(help|what can you do|how does this work|which stops|what stops|stops do you support|list (of )?stops|supported (stops|places))\b", 3.0)],
    "unsupported": [(r"\b(buy|pay|payment|ticket|pass|book (a |my )?(ticket|pass|cab|taxi|flight|train))\b", 3.0),
                    (r"\b(weather|cab|taxi|uber|ola|auto rickshaw|flight|train to (delhi|mumbai|chennai))\b", 3.0),
                    (r"\b(live|real ?time|delay|delayed|traffic|crowd(ed)?|gps|track)\b", 3.0)],
}


@dataclass
class IntentResult:
    intent: str
    confidence: float
    scores: dict


class IntentClassifier:
    def __init__(self, rules: dict = None, threshold: float = 1.0):
        self.rules = {k: [(re.compile(p), w) for p, w in v] for k, v in (rules or INTENT_RULES).items()}
        self.threshold = threshold

    def classify(self, text: str, entities: Entities, awaiting: str = None) -> IntentResult:
        t = normalise(text)
        scores = {name: sum(w for rx, w in pats if rx.search(t)) for name, pats in self.rules.items()}

        # entity evidence
        if (entities.has_location() or entities.unknown_locations) and scores["next_departure"] < 2.5:
            scores["plan_journey"] += 1.5
        if (entities.mode or entities.optimise) and not entities.has_location():
            scores["set_preference"] += 2.0
        if entities.time_raw and not entities.has_location():
            scores["modify_journey"] += 0.5
        # A short reply while the bot is waiting for a slot is an answer to it.
        if awaiting and entities.has_any() and max(scores.values()) < 2.5:
            return IntentResult("provide_info", 0.9, scores)
        # "what if" / "change" combined with an explicit new value is a modification
        if scores["modify_journey"] >= 2.0 and entities.has_any():
            scores["modify_journey"] += 1.0

        best = max(scores, key=scores.get)
        total = sum(v for v in scores.values() if v > 0) or 1.0
        if scores[best] < self.threshold:
            if entities.has_any():
                return IntentResult("provide_info", 0.5, scores)
            return IntentResult("out_of_scope", 0.0, scores)
        return IntentResult(best, round(scores[best] / total, 2), scores)
