"""Mock schedule lookup service (owner: Member 1 - Keshav Kumar Kashyap).

Turns route options (from RouteService) into timed itineraries using the
SYNTHETIC trips.csv timetable: filters by preferred departure / arrival
time, chains transfers, calculates duration and fare.
"""
from __future__ import annotations

import bisect

from .route_service import RouteService, TransportData
from .validators import hhmm_to_minutes


class ScheduleService:
    def __init__(self, data: TransportData, min_transfer_min: int = RouteService.MIN_TRANSFER_MIN):
        self.data = data
        self.min_transfer = min_transfer_min
        self.starts: dict[str, list[tuple[int, str]]] = {}
        for rid, grp in data.trips.groupby("route_id"):
            self.starts[rid] = sorted((hhmm_to_minutes(t), tid)
                                      for t, tid in zip(grp.start_time, grp.trip_id))

    def departures(self, route_id: str, stop_offset: int) -> list[tuple[int, str]]:
        """All (departure_minute_at_stop, trip_id) for a route at a stop."""
        return [(s + stop_offset, tid) for s, tid in self.starts.get(route_id, [])]

    def next_departure_at(self, leg: dict, earliest: int):
        deps = self.departures(leg["route_id"], leg["from_offset"])
        i = bisect.bisect_left([d for d, _ in deps], earliest)
        return deps[i] if i < len(deps) else None

    def _timed(self, option: dict, first_dep: int, first_trip: str):
        legs_out, t, trip = [], first_dep, first_trip
        for n, leg in enumerate(option["legs"]):
            if n > 0:
                nxt = self.next_departure_at(leg, t + self.min_transfer)
                if nxt is None:
                    return None
                t, trip = nxt
            arr = t + leg["ride_min"]
            legs_out.append({**leg, "trip_id": trip, "depart_min": t, "arrive_min": arr})
            t = arr
        dep, arr = legs_out[0]["depart_min"], legs_out[-1]["arrive_min"]
        return {
            "legs": legs_out, "transfers": option["transfers"],
            "depart_min": dep, "arrive_min": arr, "duration_min": arr - dep,
            "fare": option["fare"],
            "wait_min": sum(legs_out[k]["depart_min"] - legs_out[k - 1]["arrive_min"]
                            for k in range(1, len(legs_out))),
        }

    def find_trips(self, options: list[dict], time_min: int, time_type: str = "depart",
                   per_option: int = 2) -> list[dict]:
        """Timed itineraries for each route option.

        depart: trips leaving the source at/after time_min.
        arrive: latest trips reaching the destination at/before time_min.
        """
        results = []
        for opt in options:
            first = opt["legs"][0]
            deps = self.departures(first["route_id"], first["from_offset"])
            timed = []
            if time_type == "depart":
                for d, tid in deps:
                    if d < time_min:
                        continue
                    it = self._timed(opt, d, tid)
                    if it:
                        timed.append(it)
                    if len(timed) >= per_option:
                        break
            else:  # arrive by
                for d, tid in deps:
                    it = self._timed(opt, d, tid)
                    if it and it["arrive_min"] <= time_min:
                        timed.append(it)
                timed = timed[-per_option:]
            results.extend(timed)
        # remove duplicates that differ only by a long wait for the same trip pair
        uniq, seen = [], set()
        for it in sorted(results, key=lambda i: (i["arrive_min"], i["depart_min"])):
            key = tuple(l["trip_id"] for l in it["legs"])
            if key not in seen:
                seen.add(key)
                uniq.append(it)
        return uniq
