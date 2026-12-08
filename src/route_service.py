"""Mock route lookup service (owner: Member 1 - Keshav Kumar Kashyap).

Works on the SYNTHETIC GTFS-lite dataset in data/. Finds direct routes and
one-transfer routes between two stops, lists intermediate stops and compares
candidate itineraries.
"""
from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class TransportDataError(RuntimeError):
    pass


@dataclass
class StopMatch:
    stop_id: str
    stop_name: str
    score: float  # 1.0 = exact alias match


class TransportData:
    """Loads the CSVs once and exposes lookup structures."""

    def __init__(self, data_dir: Path | str = DEFAULT_DATA_DIR):
        data_dir = Path(data_dir)
        try:
            self.stops = pd.read_csv(data_dir / "stops.csv")
            self.routes = pd.read_csv(data_dir / "routes.csv")
            self.route_stops = pd.read_csv(data_dir / "route_stops.csv")
            self.trips = pd.read_csv(data_dir / "trips.csv")
        except FileNotFoundError as e:
            raise TransportDataError(
                f"Dataset file missing: {e.filename}. Run: python data/generate_dataset.py") from e

        self.stop_names = dict(zip(self.stops.stop_id, self.stops.stop_name))
        self.alias_to_stop: dict[str, str] = {}
        for sid, aliases in zip(self.stops.stop_id, self.stops.aliases):
            for a in str(aliases).split("|"):
                self.alias_to_stop[a.strip().lower()] = sid
        self.route_info = self.routes.set_index("route_id").to_dict("index")
        # route_id -> ordered list of (stop_id, offset_min)
        self.route_seq: dict[str, list[tuple[str, int]]] = {}
        for rid, grp in self.route_stops.sort_values(["route_id", "stop_seq"]).groupby("route_id"):
            self.route_seq[rid] = list(zip(grp.stop_id, grp.offset_min.astype(int)))


class RouteService:
    MIN_TRANSFER_MIN = 5

    def __init__(self, data: TransportData):
        self.data = data

    # ------------------------------------------------------------ stops
    def resolve_stop(self, name: str) -> Optional[StopMatch]:
        """Exact alias match first, then fuzzy match (handles typos)."""
        if not name:
            return None
        key = name.strip().lower()
        if key in self.data.alias_to_stop:
            sid = self.data.alias_to_stop[key]
            return StopMatch(sid, self.data.stop_names[sid], 1.0)
        close = difflib.get_close_matches(key, self.data.alias_to_stop.keys(), n=1, cutoff=0.8)
        if close:
            sid = self.data.alias_to_stop[close[0]]
            score = difflib.SequenceMatcher(None, key, close[0]).ratio()
            return StopMatch(sid, self.data.stop_names[sid], round(score, 2))
        return None

    def list_stops(self) -> list[str]:
        return sorted(self.data.stop_names.values())

    # ------------------------------------------------------------ routes
    def _mode_ok(self, route_id: str, mode: str) -> bool:
        return mode in (None, "any") or self.data.route_info[route_id]["mode"] == mode

    def _segment(self, route_id: str, src: str, dst: str) -> Optional[dict]:
        seq = self.data.route_seq[route_id]
        ids = [s for s, _ in seq]
        if src in ids and dst in ids and ids.index(src) < ids.index(dst):
            i, j = ids.index(src), ids.index(dst)
            info = self.data.route_info[route_id]
            n_stops = j - i
            return {
                "route_id": route_id,
                "route_short": info["route_short"],
                "route_name": info["route_name"],
                "mode": info["mode"],
                "from_stop": src,
                "to_stop": dst,
                "from_offset": seq[i][1],
                "to_offset": seq[j][1],
                "ride_min": seq[j][1] - seq[i][1],
                "intermediate_stops": [self.data.stop_names[s] for s in ids[i + 1:j]],
                "fare": int(info["fare_base"] + info["fare_per_stop"] * n_stops),
            }
        return None

    def find_routes(self, source: str, destination: str, mode: str = "any",
                    max_transfers: int = 1) -> list[dict]:
        """Return candidate route options (each a list of legs).

        Option = {"legs": [segment, ...], "transfers": int, "ride_min": int, "fare": int}
        """
        if source not in self.data.stop_names or destination not in self.data.stop_names:
            raise ValueError("unknown stop id")
        options = []
        rids = [r for r in self.data.route_seq if self._mode_ok(r, mode)]
        for r in rids:
            seg = self._segment(r, source, destination)
            if seg:
                options.append({"legs": [seg], "transfers": 0})
        if max_transfers >= 1:
            for r1 in rids:
                ids1 = [s for s, _ in self.data.route_seq[r1]]
                if source not in ids1:
                    continue
                for x in ids1[ids1.index(source) + 1:]:
                    if x == destination:
                        continue
                    for r2 in rids:
                        if self.data.route_info[r2]["route_short"] == self.data.route_info[r1]["route_short"]:
                            continue
                        s1 = self._segment(r1, source, x)
                        s2 = self._segment(r2, x, destination)
                        if s1 and s2:
                            options.append({"legs": [s1, s2], "transfers": 1})
        for o in options:
            o["ride_min"] = sum(l["ride_min"] for l in o["legs"])
            o["fare"] = sum(l["fare"] for l in o["legs"])
        # drop transfer options dominated by a direct option on the same first route
        options.sort(key=lambda o: (o["transfers"], o["ride_min"]))
        return self._dedupe(options)[:8]

    @staticmethod
    def _dedupe(options: list[dict]) -> list[dict]:
        seen, out = set(), []
        for o in options:
            key = tuple((l["route_short"], l["from_stop"], l["to_stop"]) for l in o["legs"])
            if key not in seen:
                seen.add(key)
                out.append(o)
        return out

    @staticmethod
    def compare_routes(itineraries: list[dict], optimise: str = "fastest",
                       time_type: str = "depart") -> list[dict]:
        """Rank timed itineraries by the user's preference and add a reason.

        For 'arrive by' requests 'fastest' means: leave as late as possible,
        then shortest journey (not earliest arrival).
        """
        fastest = ((lambda i: (-i["depart_min"], i["duration_min"])) if time_type == "arrive"
                   else (lambda i: (i["arrive_min"], i["duration_min"], i["fare"])))
        keys = {
            "fastest": fastest,
            "cheapest": lambda i: (i["fare"], i["arrive_min"]),
            "fewest_transfers": lambda i: (i["transfers"], i["arrive_min"]),
        }
        if optimise not in keys:
            raise ValueError(f"unsupported optimisation '{optimise}'")
        ranked = sorted(itineraries, key=keys[optimise])
        for rank, it in enumerate(ranked, 1):
            it["rank"] = rank
        if ranked:
            best = ranked[0]
            reason = {
                "fastest": (f"latest departure that still arrives on time ({best['depart_min'] // 60:02d}:{best['depart_min'] % 60:02d})"
                            if time_type == "arrive" else
                            f"earliest arrival ({best['arrive_min'] // 60:02d}:{best['arrive_min'] % 60:02d})"),
                "cheapest": f"lowest fare (Rs {best['fare']})",
                "fewest_transfers": f"{best['transfers']} transfer(s)",
            }[optimise]
            best["reason"] = reason
        return ranked

    def get_route_details(self, route_short: str) -> Optional[dict]:
        """Return detailed information about a route using its short ID."""

        matching_routes = self.data.routes[
            self.data.routes["route_short"] == route_short
        ]

        if matching_routes.empty:
            return None

        directions = []

        for _, route in matching_routes.iterrows():
            route_id = route["route_id"]

            stops = [
                {
                    "stop_id": stop_id,
                    "stop_name": self.data.stop_names[stop_id],
                    "offset_min": offset_min,
                }
                for stop_id, offset_min in self.data.route_seq[route_id]
            ]

            directions.append({
                "route_id": route_id,
                "direction": route["direction"],
                "stops": stops,
            })

        first_route = matching_routes.iloc[0]

        return {
            "route_short": route_short,
            "route_name": first_route["route_name"],
            "mode": first_route["mode"],
            "first_departure": first_route["first_dep"],
            "last_departure": first_route["last_dep"],
            "headway_min": int(first_route["headway_min"]),
            "fare_rule": {
                "base_fare": int(first_route["fare_base"]),
                "fare_per_stop": int(first_route["fare_per_stop"]),
            },
            "directions": directions,
        }

        