"""Shared contract for the NVIDIA LLM work (owner: Likhith B A).

Committed FIRST so that Keshav (LLM client), Mythili (LLM context + call log) and
Ramesh (LLM parser) can build and test their parts in parallel against the same
interfaces. Do not change these signatures without telling all three owners.

Context dict produced by MemoryManager.build_llm_context (Mythili) and consumed
by llm_nlu.parse (Ramesh):
    {"state": {"source": "Majestic" | None, "destination": ... | None,
               "time": "9:00 AM" | None, "time_type": "depart" | "arrive",
               "mode": "bus" | "metro" | "any",
               "optimise": "fastest" | "cheapest" | "fewest_transfers",
               "awaiting": "source" | "destination" | "time" | None},
     "recent_turns": [{"role": "user" | "assistant", "text": "..."}, ...]}
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Union

from .entity_extractor import Entities


@dataclass
class LLMResponse:
    text: str                    # raw model output (expected to be JSON for the parser)
    model: str
    latency_ms: float
    ok: bool
    error: Optional[str] = None


class LLMClient(ABC):
    """Implemented by Keshav in src/llm_client.py (NvidiaLLMClient)."""

    model: str = "unset"

    @abstractmethod
    def available(self) -> bool:
        """True when a key/endpoint is configured. Must not make a network call."""

    @abstractmethod
    def complete_json(self, system: str, user: str) -> LLMResponse:
        """Ask the model for a JSON answer. Must NEVER raise: report errors in LLMResponse."""


class FakeLLM(LLMClient):
    """Deterministic stand-in for tests: returns queued responses in order.

    A queued Exception is returned as a failed LLMResponse (simulating a timeout or
    HTTP error), never raised.
    """

    model = "fake-llm"

    def __init__(self, responses: list[Union[str, Exception]], available: bool = True):
        self._responses = list(responses)
        self._available = available
        self.calls: list[tuple[str, str]] = []

    def available(self) -> bool:
        return self._available

    def complete_json(self, system: str, user: str) -> LLMResponse:
        self.calls.append((system, user))
        if not self._available:
            return LLMResponse("", self.model, 0.0, False, "not_available")
        if not self._responses:
            return LLMResponse("", self.model, 0.0, False, "no_queued_response")
        r = self._responses.pop(0)
        if isinstance(r, Exception):
            return LLMResponse("", self.model, 0.0, False, f"{type(r).__name__}: {r}")
        return LLMResponse(r, self.model, 1.0, True)


@dataclass
class NLUResult:
    """Returned by llm_nlu.parse (Ramesh)."""
    intent: str
    confidence: float
    entities: Entities
    source: str                  # "llm" or "rules"
    fallback_reason: Optional[str] = None
    latency_ms: float = 0.0
