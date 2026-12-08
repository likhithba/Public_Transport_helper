"""Dataset integrity validation for the transport network."""

from pathlib import Path
import pandas as pd


# Locate the project and data folders
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"


def load_dataset():
    """Load all transport CSV files."""

    stops = pd.read_csv(DATA_DIR / "stops.csv")
    routes = pd.read_csv(DATA_DIR / "routes.csv")
    route_stops = pd.read_csv(DATA_DIR / "route_stops.csv")
    trips = pd.read_csv(DATA_DIR / "trips.csv")

    return stops, routes, route_stops, trips


def check_duplicate_stop_ids(stops):
    """Check whether any stop ID is repeated."""

    duplicates = stops[
        stops["stop_id"].duplicated(keep=False)
    ]

    if not duplicates.empty:
        print("FAILED: Duplicate stop IDs found:")
        print(duplicates[["stop_id", "stop_name"]])
        return False

    print("PASSED: All stop IDs are unique.")
    return True

def check_duplicate_route_ids(routes):
    """Check whether any route ID is repeated."""

    duplicates = routes[
        routes["route_id"].duplicated(keep=False)
    ]

    if not duplicates.empty:
        print("FAILED: Duplicate route IDs found:")
        print(duplicates[["route_id", "route_short"]])
        return False

    print("PASSED: All route IDs are unique.")
    return True

def check_route_stop_references(stops, route_stops):
    """Check whether every route stop exists in stops.csv."""

    valid_stop_ids = set(stops["stop_id"])

    invalid = route_stops[
        ~route_stops["stop_id"].isin(valid_stop_ids)
    ]

    if not invalid.empty:
        print("FAILED: Unknown stop IDs found:")
        print(invalid[["route_id", "stop_id"]])
        return False

    print("PASSED: All route stops reference valid stop IDs.")
    return True

def check_duplicate_stop_sequences(route_stops):
    """Check for duplicate sequence numbers within a route."""

    duplicates = route_stops.duplicated(
        subset=["route_id", "stop_seq"],
        keep=False
    )

    if duplicates.any():
        print("FAILED: Duplicate stop sequences found:")
        print(route_stops[duplicates])
        return False

    print("PASSED: No duplicate stop sequences found.")
    return True

def check_route_references(routes, route_stops):
    """Check whether every route stop references an existing route."""

    valid_route_ids = set(routes["route_id"])

    invalid = route_stops[
        ~route_stops["route_id"].isin(valid_route_ids)
    ]

    if not invalid.empty:
        print("FAILED: Unknown route IDs found:")
        print(invalid[["route_id", "stop_id"]])
        return False

    print("PASSED: All route stops reference valid route IDs.")
    return True

def check_trip_route_references(routes, trips):
    """Check whether every trip references an existing route."""

    valid_route_ids = set(routes["route_id"])

    invalid = trips[
        ~trips["route_id"].isin(valid_route_ids)
    ]

    if not invalid.empty:
        print("FAILED: Unknown route IDs found in trips:")
        print(invalid[["trip_id", "route_id"]])
        return False

    print("PASSED: All trips reference valid route IDs.")
    return True

def check_duplicate_trip_ids(trips):
    """Check whether any trip ID is repeated."""

    duplicates = trips[
        trips["trip_id"].duplicated(keep=False)
    ]

    if not duplicates.empty:
        print("FAILED: Duplicate trip IDs found:")
        print(duplicates[["trip_id", "route_id"]])
        return False

    print("PASSED: All trip IDs are unique.")
    return True

def check_valid_stop_sequences(route_stops):
    """Check that each route has consecutive stop sequence numbers starting at 0."""

    failed_routes = []

    for route_id, group in route_stops.groupby("route_id"):
        sequences = sorted(group["stop_seq"].tolist())
        expected = list(range(len(sequences)))

        if sequences != expected:
            failed_routes.append({
                "route_id": route_id,
                "actual": sequences,
                "expected": expected
            })

    if failed_routes:
        print("FAILED: Invalid stop sequences found:")
        for route in failed_routes:
            print(route)
        return False

    print("PASSED: All routes have consecutive stop sequences starting at 0.")
    return True


def calculate_network_coverage(stops, route_stops):
    """Calculate the percentage of stops served by at least one route."""

    total_stops = stops["stop_id"].nunique()

    served_stop_ids = set(route_stops["stop_id"].unique())
    all_stop_ids = set(stops["stop_id"].unique())

    unserved_stop_ids = all_stop_ids - served_stop_ids

    served_stops = len(all_stop_ids & served_stop_ids)

    coverage_percentage = (
        (served_stops / total_stops) * 100
        if total_stops > 0 else 0
    )

    print("NETWORK COVERAGE REPORT")
    print("-----------------------")
    print(f"Total stops: {total_stops}")
    print(f"Stops served by routes: {served_stops}")
    print(f"Unserved stops: {len(unserved_stop_ids)}")
    print(f"Coverage: {coverage_percentage:.2f}%")

    if unserved_stop_ids:
        print("Unserved stop details:")
        print(
            stops[stops["stop_id"].isin(unserved_stop_ids)][
                ["stop_id", "stop_name"]
            ]
        )

    return coverage_percentage

def main():
    """Run all dataset integrity and network coverage checks."""

    print("\n========== DATASET VALIDATION ==========\n")

    stops, routes, route_stops, trips = load_dataset()

    checks = [
        ("Unique stop IDs",
         check_duplicate_stop_ids(stops)),

        ("Unique route IDs",
         check_duplicate_route_ids(routes)),

        ("Valid stop references",
         check_route_stop_references(stops, route_stops)),

        ("Unique stop sequences",
         check_duplicate_stop_sequences(route_stops)),

        ("Valid route references",
         check_route_references(routes, route_stops)),

        ("Valid trip route references",
         check_trip_route_references(routes, trips)),

        ("Unique trip IDs",
         check_duplicate_trip_ids(trips)),

        ("Consecutive stop sequences",
         check_valid_stop_sequences(route_stops)),
    ]

    print("\n========== NETWORK COVERAGE ==========\n")

    coverage = calculate_network_coverage(stops, route_stops)

    print("\n========== FINAL SUMMARY ==========\n")

    passed = sum(result for _, result in checks)
    total = len(checks)

    for name, result in checks:
        status = "PASSED" if result else "FAILED"
        print(f"{name}: {status}")

    print(f"\nIntegrity checks: {passed}/{total} passed")
    print(f"Network coverage: {coverage:.2f}%")

    if passed == total:
        print("\nAll dataset integrity checks passed.")
    else:
        print("\nSome dataset integrity checks failed.")


if __name__ == "__main__":
    main()

