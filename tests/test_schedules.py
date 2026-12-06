"""Schedule tool tests (Member 1)."""
from src.validators import validate_itinerary


def test_depart_filter(routes, schedules):
    its = schedules.find_trips(routes.find_routes("MAJ", "ECY"), 8 * 60 + 30)
    assert its and all(i["depart_min"] >= 8 * 60 + 30 for i in its)
    assert all(validate_itinerary(i).ok for i in its)


def test_arrive_by_filter(routes, schedules):
    its = schedules.find_trips(routes.find_routes("MAJ", "WHF"), 18 * 60, "arrive")
    assert its and all(i["arrive_min"] <= 18 * 60 for i in its)


def test_duration_and_fare(routes, schedules):
    it = schedules.find_trips(routes.find_routes("MAJ", "ECY", mode="bus"), 9 * 60)[0]
    assert it["duration_min"] == it["arrive_min"] - it["depart_min"]
    assert it["fare"] > 0


def test_transfer_respects_min_connection(routes, schedules):
    for it in schedules.find_trips(routes.find_routes("HSR", "WHF"), 9 * 60):
        a, b = it["legs"]
        assert b["depart_min"] - a["arrive_min"] >= schedules.min_transfer


def test_no_service_late_night(routes, schedules):
    assert schedules.find_trips(routes.find_routes("MAJ", "ECY"), 23 * 60 + 30) == []


def test_no_service_arrive_too_early(routes, schedules):
    assert schedules.find_trips(routes.find_routes("MAJ", "AIR"), 5 * 60, "arrive") == []
