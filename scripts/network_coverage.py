
"""Measure actual journey reachability before and after adding B107."""

from pathlib import Path
import copy
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.route_service import RouteService, TransportData


EVIDENCE_DIR = ROOT_DIR / "evidence"
NEW_ROUTE_IDS = {"B107-O", "B107-I"}
NEW_STOP_IDS = {"HOS", "BOM2"}


def create_baseline_data(current_data):
    """Reconstruct the network before B107 was added."""

    baseline = copy.copy(current_data)

    baseline.stops = current_data.stops[
        ~current_data.stops["stop_id"].isin(NEW_STOP_IDS)
    ].copy()

    baseline.routes = current_data.routes[
        ~current_data.routes["route_id"].isin(NEW_ROUTE_IDS)
    ].copy()

    baseline.route_stops = current_data.route_stops[
        ~current_data.route_stops["route_id"].isin(NEW_ROUTE_IDS)
    ].copy()

    baseline.trips = current_data.trips[
        ~current_data.trips["route_id"].isin(NEW_ROUTE_IDS)
    ].copy()

    baseline.stop_names = dict(
        zip(baseline.stops.stop_id, baseline.stops.stop_name)
    )

    baseline.route_info = baseline.routes.set_index(
        "route_id"
    ).to_dict("index")

    baseline.route_seq = {}

    for route_id, group in baseline.route_stops.sort_values(
        ["route_id", "stop_seq"]
    ).groupby("route_id"):
        baseline.route_seq[route_id] = list(
            zip(group.stop_id, group.offset_min.astype(int))
        )

    return baseline


def measure_reachability(data):
    """Check every ordered pair of distinct stops."""

    service = RouteService(data)
    stop_ids = sorted(data.stop_names)

    total_pairs = 0
    reachable_pairs = 0
    unreachable_pairs = []

    for source in stop_ids:
        for destination in stop_ids:
            if source == destination:
                continue

            total_pairs += 1

            options = service.find_routes(
                source=source,
                destination=destination,
                mode="any",
                max_transfers=1,
            )

            if options:
                reachable_pairs += 1
            else:
                unreachable_pairs.append((source, destination))

    unreachable_count = len(unreachable_pairs)

    coverage = (
        reachable_pairs / total_pairs * 100
        if total_pairs else 0
    )

    return {
        "total_pairs": total_pairs,
        "reachable_pairs": reachable_pairs,
        "unreachable_count": unreachable_count,
        "coverage": coverage,
        "unreachable_pairs": unreachable_pairs,
    }


def main():
    print("\n========== NETWORK REACHABILITY ==========\n")

    current_data = TransportData()

    baseline_data = create_baseline_data(current_data)

    before = measure_reachability(baseline_data)
    after = measure_reachability(current_data)

    print("BEFORE B107")
    print(f"Total pairs: {before['total_pairs']}")
    print(f"Reachable: {before['reachable_pairs']}")
    print(f"Unreachable: {before['unreachable_count']}")
    print(f"Coverage: {before['coverage']:.2f}%")

    print("\nAFTER B107")
    print(f"Total pairs: {after['total_pairs']}")
    print(f"Reachable: {after['reachable_pairs']}")
    print(f"Unreachable: {after['unreachable_count']}")
    print(f"Coverage: {after['coverage']:.2f}%")

    print("\nCHANGE")
    print(
        "Reachability change: "
        f"{after['reachable_pairs'] - before['reachable_pairs']:+d} pairs"
    )

    lines = [
        "# Network Reachability Report",
        "",
        "## Methodology",
        "",
        "- Uses the actual `RouteService.find_routes()` implementation.",
        "- Checks every ordered pair of distinct stops.",
        "- Allows direct journeys and up to one transfer.",
        "- Uses mode `any`.",
        "- Before B107 excludes B107-O, B107-I, HOS and BOM2.",
        "- After B107 uses the current dataset.",
        "",
        "## Results",
        "",
        "| Metric | Before B107 | After B107 |",
        "|---|---:|---:|",
        f"| Stops | {len(baseline_data.stop_names)} | {len(current_data.stop_names)} |",
        f"| Ordered pairs | {before['total_pairs']} | {after['total_pairs']} |",
        f"| Reachable pairs | {before['reachable_pairs']} | {after['reachable_pairs']} |",
        f"| Unreachable pairs | {before['unreachable_count']} | {after['unreachable_count']} |",
        f"| Reachability | {before['coverage']:.2f}% | {after['coverage']:.2f}% |",
        "",
        "## Change",
        "",
        f"- Reachable pair change: {after['reachable_pairs'] - before['reachable_pairs']:+d}",
        f"- Unreachable pair change: {after['unreachable_count'] - before['unreachable_count']:+d}",
        "",
        "## Unreachable journeys after B107",
        "",
    ]

    if after["unreachable_pairs"]:
        lines.extend(
            f"- {source} ({current_data.stop_names[source]}) -> "
            f"{destination} ({current_data.stop_names[destination]})"
            for source, destination in after["unreachable_pairs"]
        )
    else:
        lines.append("None. All ordered pairs are reachable.")

    lines.extend([
        "",
        "## Interpretation",
        "",
        "Reachability measures whether the current routing algorithm can find "
        "a journey, not merely whether a stop appears on a route.",
        "",
        "The before comparison reconstructs the previous network by excluding "
        "the B107 route and its two newly introduced stops.",
        "",
        "All dataset values are synthetic demonstration data.",
        "",
    ])

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    report_path = EVIDENCE_DIR / "network_coverage.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")

    print(f"\nReport saved to: {report_path}")


if __name__ == "__main__":
    main()

