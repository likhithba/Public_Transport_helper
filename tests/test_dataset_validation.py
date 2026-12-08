
import pandas as pd

import scripts.validate_dataset as validation

from scripts.validate_dataset import check_trips_within_service_hours, check_unique_stop_aliases

from scripts.validate_dataset import check_increasing_offsets, check_inbound_routes_reverse_outbound


def test_increasing_offsets_detects_invalid_offsets():
    route_stops = pd.DataFrame([
        {"route_id": "B101-O", "stop_seq": 0, "offset_min": 0},
        {"route_id": "B101-O", "stop_seq": 1, "offset_min": 20},
        {"route_id": "B101-O", "stop_seq": 2, "offset_min": 15},
    ])

    assert check_increasing_offsets(route_stops) is False



def test_trips_outside_service_hours_are_detected():
    routes = pd.DataFrame([
        {
            "route_id": "B101-O",
            "first_dep": "05:30",
            "last_dep": "22:00",
        }
    ])

    trips = pd.DataFrame([
        {
            "trip_id": "B101-O-001",
            "route_id": "B101-O",
            "start_time": "03:30",
        }
    ])

    assert check_trips_within_service_hours(routes, trips) is False

def test_duplicate_stop_aliases_are_detected():
    stops = pd.DataFrame([
        {
            "stop_id": "ST01",
            "stop_name": "Stop One",
            "aliases": "central|main stop",
        },
        {
            "stop_id": "ST02",
            "stop_name": "Stop Two",
            "aliases": "market|central",
        },
    ])

    assert check_unique_stop_aliases(stops) is False

def test_inbound_route_must_reverse_outbound_route():
    routes = pd.DataFrame([
        {"route_id": "B101-O", "route_short": "B101", "direction": "outbound"},
        {"route_id": "B101-I", "route_short": "B101", "direction": "inbound"},
    ])

    route_stops = pd.DataFrame([
        {"route_id": "B101-O", "stop_seq": 0, "stop_id": "MAJ"},
        {"route_id": "B101-O", "stop_seq": 1, "stop_id": "LAL"},
        {"route_id": "B101-O", "stop_seq": 2, "stop_id": "ECY"},

        # Deliberately incorrect inbound order
        {"route_id": "B101-I", "stop_seq": 0, "stop_id": "ECY"},
        {"route_id": "B101-I", "stop_seq": 1, "stop_id": "MAJ"},
        {"route_id": "B101-I", "stop_seq": 2, "stop_id": "LAL"},
    ])

    assert check_inbound_routes_reverse_outbound(routes, route_stops) is False

def test_unreachable_stop_from_majestic_is_detected(monkeypatch):
    stops = pd.DataFrame([
        {"stop_id": "MAJ", "stop_name": "Majestic"},
        {"stop_id": "HOS", "stop_name": "Hosa Road"},
    ])

    class FakeRouteService:
        def __init__(self, data):
            pass

        def find_routes(self, source, destination, mode, max_transfers):
            return []  # Simulate no available route

    monkeypatch.setattr(validation, "RouteService", FakeRouteService)

    assert validation.check_reachability_from_majestic(stops) is False

def test_route_without_trips_is_detected():
    routes = pd.DataFrame([
        {
            "route_id": "B101-O",
            "first_dep": "05:30",
            "last_dep": "22:00",
        },
        {
            "route_id": "B102-O",
            "first_dep": "06:00",
            "last_dep": "21:00",
        },
    ])

    trips = pd.DataFrame([
        {
            "trip_id": "B101-O-001",
            "route_id": "B101-O",
            "start_time": "06:00",
        }
    ])

    assert check_trips_within_service_hours(routes, trips) is False

