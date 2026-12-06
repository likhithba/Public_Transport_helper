# transport-network Specification

## Purpose
Synthetic bus and metro network and the route and schedule lookup tools built on it (owner: Keshav).
Code: `data/generate_dataset.py`, `src/route_service.py`, `src/schedule_service.py`.

## Requirements

### Requirement: Synthetic GTFS-lite dataset
The system SHALL load stops, routes, route stops and trips from `data/*.csv`, generated deterministically by
`data/generate_dataset.py` with outbound and inbound variants for every route, and SHALL label all of it as simulated.

#### Scenario: Regenerating the dataset is reproducible
- **WHEN** `python data/generate_dataset.py` is run twice
- **THEN** both runs produce byte-identical CSV files

### Requirement: Route lookup
The system SHALL return direct and one-transfer route options between two stops, filtered by mode, with
intermediate stops, ride time and simulated fare for every leg.

#### Scenario: Direct route with intermediate stops
- **WHEN** `find_routes("MAJ", "ECY")` is called
- **THEN** a direct B101 option is returned whose intermediate stops include Jayanagar

#### Scenario: No route for a mode
- **WHEN** `find_routes("HEB", "AIR", mode="metro")` is called
- **THEN** an empty list is returned

### Requirement: Schedule lookup
The system SHALL return timed itineraries that depart at or after a time (depart) or arrive at or before a time
(arrive), with at least 5 minutes for a transfer.

#### Scenario: Late-night request has no service
- **WHEN** trips from Majestic to Electronic City are requested after 23:30
- **THEN** no itinerary is returned
