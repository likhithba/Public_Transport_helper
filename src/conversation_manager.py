"""Top-level orchestrator (owner: Member 2 - Likhith B A).

Pipeline for one user turn:
    validate input -> extract entities -> load state (SQLite) -> classify intent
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

from . import response_generator as RG
from . import validators as V
from .dialogue_manager import DialogueManager
from .entity_extractor import EntityExtractor
from .intent_classifier import IntentClassifier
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


class ConversationManager:
    def __init__(self, db_path: Path | str | None = None,
                 data_dir: Path | str = DEFAULT_DATA_DIR):
        db_path = db_path or os.getenv("JOURNEY_DB_PATH") or DEFAULT_DB_PATH
        self.data = TransportData(data_dir)
        self.memory = MemoryManager(db_path)
        self.tools = ToolRegistry(self.data, self.memory)
        self.extractor = EntityExtractor(self.data.alias_to_stop, self.data.stop_names)
        self.classifier = IntentClassifier()
        self.dm = DialogueManager(self.tools, self.memory, self.data.stop_names)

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
            ent = self.extractor.extract(clean)
            ir = self.classifier.classify(clean, ent, awaiting=state.get("awaiting"))
            out = self.dm.handle(session_id, turn, ir, ent, state)
            self.memory.save_state(session_id, out.state)
            reply = BotReply(out.text, ir.intent, ir.confidence, out.action, out.state,
                             ent.as_dict(), [self._fmt(c) for c in self.tools.calls_this_turn], turn)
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
