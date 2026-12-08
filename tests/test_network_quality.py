"""Tests for Keshav's network quality contribution."""


def test_hosa_road_can_be_resolved(routes):
    result = routes.resolve_stop("Hosa Road")

    assert result is not None
    assert result.stop_id == "HOS"
    assert result.stop_name == "Hosa Road"


def test_bommasandra_can_be_resolved(routes):
    result = routes.resolve_stop("Bommasandra")

    assert result is not None
    assert result.stop_id == "BOM2"
    assert result.stop_name == "Bommasandra"

def test_b107_outbound_route(routes):
    options = routes.find_routes("HOS", "BOM2", mode="bus")

    direct_routes = [
        option for option in options
        if option["transfers"] == 0
    ]

    assert direct_routes

    b107 = next(
        option for option in direct_routes
        if option["legs"][0]["route_short"] == "B107"
    )

    leg = b107["legs"][0]

    assert leg["from_stop"] == "HOS"
    assert leg["to_stop"] == "BOM2"
    assert leg["ride_min"] == 45
    assert leg["intermediate_stops"] == ["Electronic City"]


def test_b107_inbound_route(routes):
    options = routes.find_routes("BOM2", "HOS", mode="bus")

    direct_routes = [
        option for option in options
        if option["transfers"] == 0
    ]

    b107 = next(
        option for option in direct_routes
        if option["legs"][0]["route_short"] == "B107"
    )

    leg = b107["legs"][0]

    assert leg["from_stop"] == "BOM2"
    assert leg["to_stop"] == "HOS"
    assert leg["ride_min"] == 45
    assert leg["intermediate_stops"] == ["Electronic City"]


def test_b107_is_bus_only(routes):
    bus_options = routes.find_routes("HOS", "BOM2", mode="bus")
    metro_options = routes.find_routes("HOS", "BOM2", mode="metro")

    assert any(
        option["legs"][0]["route_short"] == "B107"
        for option in bus_options
        if option["transfers"] == 0
    )

    assert not any(
        option["legs"][0]["route_short"] == "B107"
        for option in metro_options
    )


    