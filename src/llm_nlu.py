"""LLM-based NLU parser with strict validation and deterministic rule fallback (owner: Ramesh Chaudhary)."""
from __future__ import annotations

import json
import re
import time
from typing import Optional

from . import validators as V
from .entity_extractor import Entities, EntityExtractor
from .intent_classifier import INTENT_RULES, IntentClassifier
from .llm_types import LLMClient, NLUResult
from .route_service import DEFAULT_DATA_DIR, RouteService, TransportData

ALLOWED_INTENTS = sorted(set(INTENT_RULES.keys()) | {"provide_info", "out_of_scope"})

SYSTEM_PROMPT = f"""You are an NLU parser for a Bengaluru bus and metro journey planner.
Classify the user's utterance and extract travel slots into a single JSON object.

Allowed intents:
{", ".join(ALLOWED_INTENTS)}

Required JSON keys:
- "intent": one of the allowed intents above
- "source": origin stop name copied as the user wrote it, or null
- "destination": destination stop name copied as the user wrote it, or null
- "time": time expression copied as the user wrote it (e.g. "9 am", "now", "18:00"), or null
- "time_type": "depart" or "arrive" ONLY if explicitly stated or clearly implied (e.g. "by 6 pm" -> "arrive", "leave at 9" -> "depart"), otherwise null
- "mode": "bus", "metro", or "any", or null
- "optimise": "fastest", "cheapest", or "fewest_transfers", or null

Rules:
- Reply with JSON only (no markdown, no explanation).
- Use null when a slot is not mentioned.
- Copy place names exactly as the user wrote them.

Examples:
User context: {{"state": {{"awaiting": null}}, "recent_turns": []}}
Utterance: "I want to go from Majestic to Electronic City at 9 am"
JSON: {{"intent": "plan_journey", "source": "Majestic", "destination": "Electronic City", "time": "9 am", "time_type": null, "mode": null, "optimise": null}}

User context: {{"state": {{"awaiting": null}}, "recent_turns": []}}
Utterance: "Reach Whitefield by 6 pm via cheapest metro"
JSON: {{"intent": "plan_journey", "source": null, "destination": "Whitefield", "time": "6 pm", "time_type": "arrive", "mode": "metro", "optimise": "cheapest"}}

User context: {{"state": {{"source": "Majestic", "awaiting": "destination"}}, "recent_turns": [{{"role": "assistant", "text": "Where would you like to go?"}}]}}
Utterance: "Indiranagar"
JSON: {{"intent": "provide_info", "source": null, "destination": "Indiranagar", "time": null, "time_type": null, "mode": null, "optimise": null}}

User context: {{"state": {{"awaiting": null}}, "recent_turns": []}}
Utterance: "What was my last trip?"
JSON: {{"intent": "recall_journey", "source": null, "destination": null, "time": null, "time_type": null, "mode": null, "optimise": null}}
"""

_DEFAULT_ROUTE_SERVICE: Optional[RouteService] = None


def _get_route_service() -> RouteService:
    global _DEFAULT_ROUTE_SERVICE
    if _DEFAULT_ROUTE_SERVICE is None:
        _DEFAULT_ROUTE_SERVICE = RouteService(TransportData(DEFAULT_DATA_DIR))
    return _DEFAULT_ROUTE_SERVICE


def _fallback_to_rules(
    text: str,
    extractor: EntityExtractor,
    classifier: IntentClassifier,
    awaiting: Optional[str],
    reason: str,
    latency_ms: float = 0.0,
) -> NLUResult:
    entities = extractor.extract(text, awaiting)
    intent_res = classifier.classify(text, entities, awaiting)
    return NLUResult(
        intent=intent_res.intent,
        confidence=intent_res.confidence,
        entities=entities,
        source="rules",
        fallback_reason=reason,
        latency_ms=round(latency_ms, 2),
    )


def _strip_code_fences(raw: str) -> str:
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
        s = re.sub(r"\s*```$", "", s)
    return s.strip()


def parse(
    text: str,
    context: Optional[dict],
    client: Optional[LLMClient],
    extractor: EntityExtractor,
    classifier: IntentClassifier,
    awaiting: Optional[str] = None,
    route_service: Optional[RouteService] = None,
) -> NLUResult:
    """Parse user utterance via LLM with strict validation and fallback to rules."""
    if client is None:
        return _fallback_to_rules(text, extractor, classifier, awaiting, "no_client")
    if not client.available():
        return _fallback_to_rules(text, extractor, classifier, awaiting, "client_unavailable")

    ctx = dict(context) if context else {"state": {}, "recent_turns": []}
    if awaiting and not ctx.get("state", {}).get("awaiting"):
        ctx = {**ctx, "state": {**ctx.get("state", {}), "awaiting": awaiting}}

    user_msg = f"Context: {json.dumps(ctx, ensure_ascii=False)}\nUtterance: {json.dumps(text, ensure_ascii=False)}"

    t0 = time.perf_counter()
    resp = client.complete_json(SYSTEM_PROMPT, user_msg)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    latency = resp.latency_ms if resp.latency_ms > 0 else elapsed_ms

    if not resp.ok:
        return _fallback_to_rules(
            text, extractor, classifier, awaiting, f"llm_error:{resp.error or 'unknown'}", latency
        )

    try:
        data = json.loads(_strip_code_fences(resp.text))
    except (json.JSONDecodeError, TypeError):
        return _fallback_to_rules(text, extractor, classifier, awaiting, "invalid_json", latency)

    if not isinstance(data, dict):
        return _fallback_to_rules(text, extractor, classifier, awaiting, "invalid_json", latency)

    intent = data.get("intent")
    if not isinstance(intent, str):  # list/object/number/null: never trust it (review: PR #5)
        return _fallback_to_rules(
            text, extractor, classifier, awaiting, f"bad_type:intent={type(intent).__name__}", latency
        )
    if intent not in ALLOWED_INTENTS:
        return _fallback_to_rules(text, extractor, classifier, awaiting, f"unknown_intent:{intent}", latency)

    # Every slot must be a string or null; a wrongly typed value (number, list, object, bool)
    # means the model ignored the schema, so the whole answer is distrusted (review: PR #5).
    for key in ("source", "destination", "time", "time_type", "mode", "optimise"):
        value = data.get(key)
        if value is not None and not isinstance(value, str):
            return _fallback_to_rules(
                text, extractor, classifier, awaiting, f"bad_type:{key}={type(value).__name__}", latency
            )

    rs = route_service or _get_route_service()
    entities = Entities()

    for role in ("source", "destination"):
        raw_place = data.get(role)
        if isinstance(raw_place, str) and raw_place.strip():
            match = rs.resolve_stop(raw_place)
            if match is not None:
                setattr(entities, role, match.stop_id)
                if raw_place.strip().lower() != match.stop_name.lower():
                    entities.fuzzy_matches[raw_place.strip()] = match.stop_name
            else:
                entities.unknown_locations.append(raw_place.strip())

    raw_time = data.get("time")
    if isinstance(raw_time, str) and raw_time.strip():
        entities.time_raw = raw_time.strip()
        tres = V.validate_time(entities.time_raw)
        if tres.ok:
            entities.time_min = tres.value
            entities.time_is_now = bool(tres.details.get("is_now"))
        else:
            entities.time_error = tres.error

    raw_tt = data.get("time_type")
    if raw_tt in ("depart", "arrive"):
        entities.time_type = raw_tt
    elif entities.time_is_now:
        entities.time_type = "depart"

    raw_mode = data.get("mode").strip().lower() if isinstance(data.get("mode"), str) and data.get("mode").strip() else None
    raw_opt = data.get("optimise").strip().lower() if isinstance(data.get("optimise"), str) and data.get("optimise").strip() else None

    if raw_mode is not None:
        mres = V.validate_preference(mode=raw_mode)
        if mres.ok:
            entities.mode = raw_mode
    if raw_opt is not None:
        ores = V.validate_preference(optimise=raw_opt)
        if ores.ok:
            entities.optimise = raw_opt

    return NLUResult(
        intent=intent,
        confidence=0.95,
        entities=entities,
        source="llm",
        fallback_reason=None,
        latency_ms=round(latency, 2),
    )