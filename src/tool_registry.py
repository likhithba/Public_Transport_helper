"""Tool / function-calling layer (L4) (owner: Member 2 - Likhith B A).

Each tool is a plain Python function registered with a name, description and
argument schema (the same shape LLM function-calling APIs use). The dialogue
manager decides WHICH tool to call from the user's intent; the registry
validates the arguments, executes the function, measures latency, catches
failures and writes every call to the SQLite tool_calls audit table.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from . import validators as V
from .route_service import RouteService, TransportData
from .schedule_service import ScheduleService


@dataclass
class ToolSpec:
    name: str
    description: str
    params: dict[str, type]          # name -> python type
    required: tuple[str, ...]
    func: Callable[..., Any]


@dataclass
class ToolResult:
    tool: str
    ok: bool
    data: Any = None
    error: Optional[str] = None
    latency_ms: float = 0.0
    args: dict = field(default_factory=dict)


class ToolRegistry:
    def __init__(self, data: TransportData, memory=None):
        self.routes = RouteService(data)
        self.schedules = ScheduleService(data)
        self.memory = memory
        self.tools: dict[str, ToolSpec] = {}
        self.calls_this_turn: list[ToolResult] = []
        self._register_defaults()

    # ------------------------------------------------------------ registration
    def register(self, spec: ToolSpec) -> None:
        self.tools[spec.name] = spec

    def _register_defaults(self) -> None:
        r, s = self.routes, self.schedules

        def resolve_stop(name: str):
            m = r.resolve_stop(name)
            return None if m is None else {"stop_id": m.stop_id, "stop_name": m.stop_name,
                                           "score": m.score}

        def find_routes(source: str, destination: str, mode: str = "any"):
            return r.find_routes(source, destination, mode)

        def get_route_details(route_short: str):
            return r.get_route_details(route_short)

        def find_trips(options: list, time_min: int, time_type: str = "depart"):
            return s.find_trips(options, time_min, time_type)

        def compare_routes(itineraries: list, optimise: str = "fastest", time_type: str = "depart"):
            return r.compare_routes(itineraries, optimise, time_type)

        def validate_preference(mode: str = None, optimise: str = None):
            res = V.validate_preference(mode, optimise)
            return {"ok": res.ok, "value": res.value, "error": res.error, "details": res.details}

        def validate_departure_time(time_min: int, time_type: str = "depart"):
            res = V.validate_departure_time(time_min, time_type)
            return {"ok": res.ok, "value": res.value, "error": res.error}

        specs = [
            ToolSpec("get_route_details","Get route details, schedule, fare rule and stops using route short ID",
                     {"route_short": str},
                     ("route_short",), get_route_details,),
            ToolSpec("resolve_stop", "Map a place name (with typos) to a stop id",
                     {"name": str}, ("name",), resolve_stop),
            ToolSpec("find_routes", "Direct and 1-transfer route options between two stops",
                     {"source": str, "destination": str, "mode": str},
                     ("source", "destination"), find_routes),
            ToolSpec("find_trips", "Timed trips for route options around a preferred time",
                     {"options": list, "time_min": int, "time_type": str},
                     ("options", "time_min"), find_trips),
            ToolSpec("compare_routes", "Rank itineraries by fastest / cheapest / fewest transfers",
                     {"itineraries": list, "optimise": str, "time_type": str}, ("itineraries",), compare_routes),
            ToolSpec("validate_preference", "Validate travel mode and optimisation preference",
                     {"mode": str, "optimise": str}, (), validate_preference),
            ToolSpec("validate_departure_time", "Validate a resolved departure/arrival time",
                     {"time_min": int, "time_type": str}, ("time_min",), validate_departure_time),
        ]
        for sp in specs:
            self.register(sp)

    def describe(self) -> list[dict]:
        return [{"name": t.name, "description": t.description,
                 "parameters": {k: v.__name__ for k, v in t.params.items()},
                 "required": list(t.required)} for t in self.tools.values()]

    
    def to_openai_tools(self) -> list[dict]:
        """Return registered tools in OpenAI-compatible function format."""

        type_mapping = {
            str: "string",
            int: "integer",
            float: "number",
            bool: "boolean",
            list: "array",
            dict: "object",
        }

        openai_tools = []

        for tool in self.tools.values():
            properties = {}

            for param_name, param_type in tool.params.items():
                properties[param_name] = {
                    "type": type_mapping[param_type]
                }

                # Lists contain structured data such as route options.
                if param_type is list:
                    properties[param_name]["items"] = {
                        "type": "object"
                    }

            openai_tools.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": {
                        "type": "object",
                        "properties": properties,
                        "required": list(tool.required),
                        "additionalProperties": False,
                    },
                },
            })

        return openai_tools


    # ------------------------------------------------------------ execution
    def start_turn(self) -> None:
        self.calls_this_turn = []

    def call(self, name: str, session_id: str = "-", turn: int = 0, **args) -> ToolResult:
        t0 = time.perf_counter()
        spec = self.tools.get(name)
        if spec is None:
            res = ToolResult(name, False, error="unknown_tool", args=args)
        else:
            err = self._check_args(spec, args)
            if err:
                res = ToolResult(name, False, error=err, args=args)
            else:
                try:
                    res = ToolResult(name, True, data=spec.func(**args), args=args)
                except Exception as e:  # tool failure is reported, never hidden
                    res = ToolResult(name, False, error=f"tool_exception: {type(e).__name__}: {e}",
                                     args=args)
        res.latency_ms = (time.perf_counter() - t0) * 1000
        self.calls_this_turn.append(res)
        if self.memory is not None:
            self.memory.log_tool_call(session_id, turn, name, self._loggable(args),
                                      "ok" if res.ok else "error",
                                      self._summary(res), res.latency_ms)
        return res

    @staticmethod
    def _check_args(spec: ToolSpec, args: dict) -> Optional[str]:
        for req in spec.required:
            if req not in args or args[req] is None:
                return f"missing_argument: {req}"
        for k, v in args.items():
            if k not in spec.params:
                return f"unexpected_argument: {k}"
            if v is not None and not isinstance(v, spec.params[k]):
                return f"bad_type: {k} expected {spec.params[k].__name__}"
        return None

    @staticmethod
    def _loggable(args: dict) -> dict:
        out = {}
        for k, v in args.items():
            out[k] = f"<{len(v)} items>" if isinstance(v, list) else v
        return out

    @staticmethod
    def _summary(res: ToolResult):
        if not res.ok:
            return {"error": res.error}
        d = res.data
        if isinstance(d, list):
            return {"count": len(d)}
        return d
