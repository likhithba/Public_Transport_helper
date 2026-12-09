"""Route tool tests (Member 1)."""
import pytest


def test_resolve_exact_and_alias(routes):
    assert routes.resolve_stop("Majestic").stop_id == "MAJ"
    assert routes.resolve_stop("ecity").stop_id == "ECY"
    assert routes.resolve_stop("KBS").stop_id == "MAJ"


def test_resolve_typo_and_unknown(routes):
    m = routes.resolve_stop("whitfield")
    assert m.stop_id == "WHF" and m.score < 1.0
    assert routes.resolve_stop("Mars") is None


def test_direct_route_has_intermediate_stops(routes):
    opts = routes.find_routes("MAJ", "ECY")
    direct = [o for o in opts if o["transfers"] == 0]
    assert direct and direct[0]["legs"][0]["route_short"] == "B101"
    assert "Jayanagar" in direct[0]["legs"][0]["intermediate_stops"]


def test_transfer_routes_found(routes):
    opts = routes.find_routes("HSR", "WHF")
    assert opts and all(o["transfers"] == 1 for o in opts)
    for o in opts:
        assert o["legs"][0]["to_stop"] == o["legs"][1]["from_stop"]


def test_mode_filter(routes):
    for o in routes.find_routes("MAJ", "WHF", mode="metro"):
        assert all(l["mode"] == "metro" for l in o["legs"])


def test_no_route_in_mode(routes):
    assert routes.find_routes("HEB", "AIR", mode="metro") == []


def test_reverse_direction(routes):
    assert routes.find_routes("ECY", "MAJ")


def test_unknown_stop_raises(routes):
    with pytest.raises(ValueError):
        routes.find_routes("XXX", "MAJ")


def test_compare_routes_orders(routes, schedules):
    its = schedules.find_trips(routes.find_routes("MAJ", "ECY"), 8 * 60 + 30)
    cheap = routes.compare_routes([dict(i) for i in its], "cheapest")
    assert [i["fare"] for i in cheap] == sorted(i["fare"] for i in cheap)
    fast = routes.compare_routes([dict(i) for i in its], "fastest")
    assert [i["arrive_min"] for i in fast] == sorted(i["arrive_min"] for i in fast)
    few = routes.compare_routes([dict(i) for i in its], "fewest_transfers")
    assert few[0]["transfers"] == 0
    with pytest.raises(ValueError):
        routes.compare_routes(its, "scenic")


def test_get_route_details_returns_route_information(routes):
    result = routes.get_route_details("B107")

    assert result is not None
    assert result["route_short"] == "B107"
    assert result["route_name"] == "Hosa Road - Bommasandra via Electronic City"
    assert result["mode"] == "bus"

    # Verify schedule details
    assert result["first_departure"] == "06:00"
    assert result["last_departure"] == "21:00"
    assert result["headway_min"] == 20

    # Verify fare information
    assert result["fare_rule"]["base_fare"] == 10
    assert result["fare_rule"]["fare_per_stop"] == 5

    # Verify both directions and their stops
    assert len(result["directions"]) == 2
    assert all(len(direction["stops"]) == 3 for direction in result["directions"])


def test_get_route_details_unknown_route_returns_none(routes):
    assert routes.get_route_details("INVALID") is None

def test_resolve_hosa_road_stop_and_aliases(routes):
    assert routes.resolve_stop("Hosa Road").stop_id == "HOS"
    assert routes.resolve_stop("hosa road bangalore").stop_id == "HOS"


def test_resolve_bommasandra_stop_and_aliases(routes):
    assert routes.resolve_stop("Bommasandra").stop_id == "BOM2"
    assert routes.resolve_stop("bommasandra bangalore").stop_id == "BOM2"


def test_b107_route_from_hosa_road_to_bommasandra(routes):
    opts = routes.find_routes("HOS", "BOM2")

    assert opts
    assert any(
        leg["route_short"] == "B107"
        for option in opts
        for leg in option["legs"]
    )


def test_b107_route_reverse_direction(routes):
    opts = routes.find_routes("BOM2", "HOS")

    assert opts
    assert any(
        leg["route_short"] == "B107"
        for option in opts
        for leg in option["legs"]
    )


