"""Dataset integrity validation for the transport network."""

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.route_service import RouteService, TransportData


# Locate the project and data folders
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
EVIDENCE_DIR = ROOT_DIR / "evidence"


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

def check_unique_stop_aliases(stops):
    """Check whether an alias is assigned to more than one stop."""

    alias_to_stops = {}

    for _, row in stops.iterrows():
        aliases = str(row["aliases"]).split("|")

        for alias in aliases:
            alias = alias.strip().lower()

            if not alias:
                continue

            alias_to_stops.setdefault(alias, []).append(row["stop_id"])

    duplicates = {
        alias: stop_ids
        for alias, stop_ids in alias_to_stops.items()
        if len(stop_ids) > 1
    }

    if duplicates:
        print("FAILED: Duplicate stop aliases found:")
        for alias, stop_ids in duplicates.items():
            print(f"{alias}: {stop_ids}")
        return False

    print("PASSED: All stop aliases are unique.")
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


def check_increasing_offsets(route_stops):
    """Check that stop offsets strictly increase along each route."""

    failed_routes = []

    for route_id, group in route_stops.groupby("route_id"):
        ordered = group.sort_values("stop_seq")
        offsets = ordered["offset_min"].tolist()

        if any(
            offsets[i] >= offsets[i + 1]
            for i in range(len(offsets) - 1)
        ):
            failed_routes.append({
                "route_id": route_id,
                "offsets": offsets,
            })

    if failed_routes:
        print("FAILED: Non-increasing route offsets found:")
        for route in failed_routes:
            print(route)
        return False

    print("PASSED: Route offsets strictly increase.")
    return True

def check_inbound_routes_reverse_outbound(routes, route_stops):
    """Check that inbound stop order reverses outbound stop order."""

    failed_routes = []

    for route_short in routes["route_short"].unique():
        matching = routes[routes["route_short"] == route_short]

        outbound = matching[matching["direction"] == "outbound"]
        inbound = matching[matching["direction"] == "inbound"]

        if len(outbound) != 1 or len(inbound) != 1:
            failed_routes.append(
                f"{route_short}: missing or duplicate direction"
            )
            continue

        outbound_id = outbound.iloc[0]["route_id"]
        inbound_id = inbound.iloc[0]["route_id"]

        outbound_stops = (
            route_stops[route_stops["route_id"] == outbound_id]
            .sort_values("stop_seq")["stop_id"]
            .tolist()
        )

        inbound_stops = (
            route_stops[route_stops["route_id"] == inbound_id]
            .sort_values("stop_seq")["stop_id"]
            .tolist()
        )

        if inbound_stops != list(reversed(outbound_stops)):
            failed_routes.append(route_short)

    if failed_routes:
        print("FAILED: Inbound routes do not reverse outbound routes:")
        for route in failed_routes:
            print(route)
        return False

    print("PASSED: All inbound routes reverse outbound routes.")
    return True

def check_reachability_from_majestic(stops):
    """Check whether every stop is reachable from Majestic."""

    data = TransportData(DATA_DIR)
    route_service = RouteService(data)

    source = "MAJ"
    unreachable = []

    for destination in stops["stop_id"]:
        if destination == source:
            continue

        try:
            routes = route_service.find_routes(
                source=source,
                destination=destination,
                mode="any",
                max_transfers=1,
            )

            if not routes:
                unreachable.append(destination)

        except ValueError:
            unreachable.append(destination)

    if unreachable:
        print("FAILED: Stops unreachable from Majestic:")
        print(unreachable)
        return False

    print("PASSED: All stops are reachable from Majestic.")
    return True


def check_trips_within_service_hours(routes, trips):
    """Check every route has trips and all trips fall within 04:00–23:59."""

    routes_without_trips = set(routes["route_id"]) - set(trips["route_id"])

    if routes_without_trips:
        print("FAILED: Routes without trips found:")
        print(sorted(routes_without_trips))
        return False

    invalid = trips[
        (trips["start_time"] < "04:00")
        | (trips["start_time"] > "23:59")
    ]

    if not invalid.empty:
        print("FAILED: Trips outside 04:00–23:59 found:")
        print(invalid[["trip_id", "route_id", "start_time"]])
        return False

    print("PASSED: Every route has trips within 04:00–23:59.")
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

def write_validation_report(checks, coverage, stops, route_stops):
    """Write dataset validation results to a Markdown report."""

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    total_stops = stops["stop_id"].nunique()
    served_stop_ids = set(route_stops["stop_id"].unique())
    served_stops = len(set(stops["stop_id"]) & served_stop_ids)

    passed = sum(result for _, result in checks)
    total = len(checks)

    report = [
        "# Dataset Validation Report",
        "",
        "## Summary",
        "",
        f"- Total stops: {total_stops}",
        f"- Stops served by routes: {served_stops}",
        f"- Stop coverage: {coverage:.2f}%",
        f"- Integrity checks passed: {passed}/{total}",
        "",
        "## Integrity Check Results",
        "",
        "| Validation | Result |",
        "|---|---|",
    ]

    for name, result in checks:
        status = "PASSED" if result else "FAILED"
        report.append(f"| {name} | {status} |")

    report.extend([
        "",
        "## Overall Status",
        "",
        "All dataset integrity checks passed."
        if passed == total
        else "Some dataset integrity checks failed.",
    ])

    report_path = EVIDENCE_DIR / "dataset_validation.md"
    report_path.write_text("\n".join(report), encoding="utf-8")

    print(f"\nEvidence report saved: {report_path}")

def main():
    """Run all dataset integrity and network coverage checks."""

    print("\n========== DATASET VALIDATION ==========\n")

    stops, routes, route_stops, trips = load_dataset()

    checks = [
        ("Unique stop IDs",
         check_duplicate_stop_ids(stops)),

        ("Unique stop aliases",
         check_unique_stop_aliases(stops)),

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

        ("Increasing route offsets",
         check_increasing_offsets(route_stops)),

        ("Trips within service hours",
         check_trips_within_service_hours(routes, trips)),

        ("Inbound routes reverse outbound",
         check_inbound_routes_reverse_outbound(routes, route_stops)),

        ("Reachability from Majestic",
         check_reachability_from_majestic(stops)),
    ]

    print("\n========== NETWORK COVERAGE ==========\n")

    coverage = calculate_network_coverage(stops, route_stops)

    write_validation_report(checks, coverage, stops, route_stops)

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

