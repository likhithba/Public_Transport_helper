"""Validator tests (Member 4)."""
import pytest

from src import validators as V


@pytest.mark.parametrize("raw,expected", [
    ("9 am", 540), ("9:30 pm", 1290), ("21:15", 1275), ("noon", 720),
    ("12 am", 0), ("12 pm", 720), ("7", 420), ("5", 1020)])
def test_valid_times(raw, expected):
    r = V.validate_time(raw)
    assert r.ok and r.value == expected


@pytest.mark.parametrize("raw", ["25:70", "13 pm", "24:00", "abc", "99"])
def test_invalid_times(raw):
    assert not V.validate_time(raw).ok


def test_now_uses_demo_clock():
    assert V.validate_time("now").value == 8 * 60


def test_input_validation():
    assert V.validate_user_input("").error == "empty_input"
    assert V.validate_user_input("   ").error == "empty_input"
    assert V.validate_user_input("???").error == "no_meaningful_content"
    assert V.validate_user_input("x" * 400).error == "too_long"
    assert V.validate_user_input(" Majestic ").value == "Majestic"


def test_preferences():
    assert V.validate_preference("bus", "cheapest").ok
    assert V.validate_preference("ferry").error == "invalid_mode"
    assert V.validate_preference(optimise="scenic").error == "invalid_optimise"


def test_journey_and_departure_checks():
    assert V.validate_journey("MAJ", "MAJ").error == "same_source_destination"
    assert V.validate_journey(None, "MAJ").error == "missing_source"
    assert V.validate_departure_time(2000).error == "invalid_time"
    assert V.validate_departure_time(600, "sometime").error == "invalid_time_type"


def test_itinerary_output_validation():
    good = {"legs": [1], "depart_min": 10, "arrive_min": 20, "duration_min": 10,
            "fare": 5, "transfers": 0}
    assert V.validate_itinerary(good).ok
    assert not V.validate_itinerary({**good, "arrive_min": 5}).ok
    assert not V.validate_itinerary({**good, "duration_min": 99}).ok
