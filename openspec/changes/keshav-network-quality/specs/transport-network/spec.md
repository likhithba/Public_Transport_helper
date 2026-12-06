## ADDED Requirements

### Requirement: Extended synthetic network
The dataset SHALL contain at least 20 stops and 10 routes, and the new route SHALL share at least one stop with
an existing route so that new one-transfer journeys become possible.

#### Scenario: New stop is reachable
- **WHEN** `find_routes` is called from Majestic to one of the new stops
- **THEN** at least one direct or one-transfer option is returned

### Requirement: Route detail tool
The system SHALL provide a registered tool `get_route_details(route_short)` that returns the ordered stop names,
mode, first and last departure, headway in minutes and the fare rule for both directions of a route.

#### Scenario: Known route
- **WHEN** `get_route_details("B101")` is called through `ToolRegistry.call`
- **THEN** the result lists Majestic first and Electronic City last for the outbound direction and the call is logged

#### Scenario: Unknown route
- **WHEN** `get_route_details("X999")` is called
- **THEN** the tool returns no data without raising, and the logged status is `ok`

### Requirement: Dataset integrity validation
The project SHALL include `scripts/validate_dataset.py`, which runs all integrity checks, writes
`evidence/dataset_validation.md` and exits with a non-zero status if any check fails.

#### Scenario: Clean dataset
- **WHEN** the script runs on the committed dataset
- **THEN** every check reports PASS and the exit status is 0

#### Scenario: Broken reference is caught
- **WHEN** a test feeds the checks a route stop whose stop id does not exist
- **THEN** that check reports the bad stop id

### Requirement: Network coverage analysis
The project SHALL include `scripts/network_coverage.py`, which reports for every ordered stop pair whether it is
reachable directly, with one transfer or not at all, and writes summary percentages to `evidence/network_coverage.md`.

#### Scenario: Coverage report generated
- **WHEN** the script runs
- **THEN** the report lists the totals for direct, one-transfer and unreachable pairs, and these add up to n × (n − 1)
