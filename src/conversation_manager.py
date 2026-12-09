"""Top-level orchestrator (owner: Member 2 - Likhith B A).

Pipeline for one user turn:
    validate input -> extract entities -> load state (SQLite) -> classify intent
    (NLU_MODE=rules: rule-based extractor + classifier;
     NLU_MODE=llm:   memory context -> NVIDIA LLM parser -> validation, falling back to the rules)
    -> dialogue manager (tools + decisions) -> save message/state -> reply
Any unexpected exception is caught here so the UI never crashes; the error is
returned as a polite message and recorded with action='internal_error'.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from database.database import DEFAULT_DB_PATH

from . import llm_nlu
from . import response_generator as RG
from . import validators as V
from .dialogue_manager import DialogueManager
from .entity_extractor import EntityExtractor
from .intent_classifier import IntentClassifier, IntentResult
from .llm_types import LLMClient
from .memory_manager import MemoryManager
from .route_service import DEFAULT_DATA_DIR, TransportData
from .tool_registry import ToolRegistry

log = logging.getLogger("journey_helper")


@dataclass
class BotReply:
    text: str
    intent: str
    confidence: float
    action: str
    state: dict
    entities: dict = field(default_factory=dict)
    tool_calls: list = field(default_factory=list)
    turn: int = 0
    nlu_source: str = "rules"              # which parser produced intent + entities: "llm" or "rules"
    fallback_reason: Optional[str] = None  # set when LLM mode fell back to the rules
    nlu_latency_ms: float = 0.0


class ConversationManager:
    def __init__(self, db_path: Path | str | None = None,
                 data_dir: Path | str = DEFAULT_DATA_DIR,
                 nlu_mode: Optional[str] = None,
                 llm_client: Optional[LLMClient] = None):
        db_path = db_path or os.getenv("JOURNEY_DB_PATH") or DEFAULT_DB_PATH
        self.data = TransportData(data_dir)
        self.memory = MemoryManager(db_path, stop_names=self.data.stop_names)
        self.tools = ToolRegistry(self.data, self.memory)
        self.extractor = EntityExtractor(self.data.alias_to_stop, self.data.stop_names)
        self.classifier = IntentClassifier()
        self.dm = DialogueManager(self.tools, self.memory, self.data.stop_names)

        # NLU mode: 'rules' (default, needs no key) or 'llm' (NVIDIA model with rule fallback).
        mode = (nlu_mode or os.getenv("NLU_MODE") or "rules").strip().lower()
        self.nlu_mode = mode if mode in ("rules", "llm") else "rules"
        self.llm_client: Optional[LLMClient] = llm_client
        if self.nlu_mode == "llm" and self.llm_client is None:
            try:
                from .llm_client import NvidiaLLMClient  # imported lazily: rules mode needs no openai package
                self.llm_client = NvidiaLLMClient()
            except Exception as e:  # missing package / bad config -> parse() falls back to rules
                log.warning("LLM client unavailable, using rules: %s", e)
                self.llm_client = None

    def _understand(self, session_id: str, turn: int, text: str, state: dict):
        """Return (intent_result, entities, nlu_source, fallback_reason, latency_ms)."""
        awaiting = state.get("awaiting")
        if self.nlu_mode != "llm":
            ent = self.extractor.extract(text, awaiting)
            return self.classifier.classify(text, ent, awaiting=awaiting), ent, "rules", None, 0.0

        ctx = self.memory.build_llm_context(session_id, stop_names=self.data.stop_names)
        res = llm_nlu.parse(text, ctx, self.llm_client, self.extractor, self.classifier,
                            awaiting=awaiting, route_service=self.tools.routes)
        model = getattr(self.llm_client, "model", None) or "nvidia-unconfigured"
        self.memory.log_llm_call(session_id, turn, model, ok=(res.source == "llm"),
                                 latency_ms=res.latency_ms,
                                 used_fallback=(res.source != "llm"),
                                 error=res.fallback_reason)
        ir = IntentResult(res.intent, res.confidence, {})
        return ir, res.entities, res.source, res.fallback_reason, res.latency_ms

    def start_session(self, session_id: Optional[str] = None) -> str:
        return self.memory.create_session(session_id)

    def handle(self, session_id: str, text: Optional[str]) -> BotReply:
        if not self.memory.session_exists(session_id):
            self.memory.create_session(session_id)
        turn = self.memory.next_turn(session_id)
        self.tools.start_turn()
        state = self.memory.get_state(session_id)

        check = V.validate_user_input(text)
        if not check.ok:
            reply = BotReply(RG.ERRORS[check.error], "invalid_input", 1.0, "input_error",
                             state, turn=turn)
            self.memory.add_message(session_id, turn, "user", text or "", "invalid_input")
            self.memory.add_message(session_id, turn, "assistant", reply.text, "invalid_input")
            return reply

        clean = check.value
        try:
            ir, ent, source, reason, nlu_ms = self._understand(session_id, turn, clean, state)
            out = self.dm.handle(session_id, turn, ir, ent, state)
            self.memory.save_state(session_id, out.state)
            reply = BotReply(out.text, ir.intent, ir.confidence, out.action, out.state,
                             ent.as_dict(), [self._fmt(c) for c in self.tools.calls_this_turn], turn,
                             nlu_source=source, fallback_reason=reason, nlu_latency_ms=nlu_ms)
        except Exception as e:  # last-resort safety net
            log.exception("internal error")
            reply = BotReply("Sorry, something went wrong on my side. Your trip details are saved; "
                             "please rephrase or try again.", "error", 0.0, "internal_error",
                             state, turn=turn)
            reply.entities = {"exception": f"{type(e).__name__}: {e}"}

        self.memory.add_message(session_id, turn, "user", clean, reply.intent)
        self.memory.add_message(session_id, turn, "assistant", reply.text, reply.intent)
        self.memory.touch(session_id)
        return reply

    @staticmethod
    def _fmt(c) -> dict:
        args = {k: (f"<{len(v)} items>" if isinstance(v, list) else v) for k, v in c.args.items()}
        if c.ok:
            res = f"{len(c.data)} result(s)" if isinstance(c.data, list) else c.data
        else:
            res = c.error
        return {"tool": c.tool, "args": args, "ok": c.ok, "result": res,
                "latency_ms": round(c.latency_ms, 2)}
