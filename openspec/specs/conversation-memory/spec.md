# conversation-memory Specification

## Purpose
Persistent L5 memory in SQLite (owner: Mythili). Code: `database/database.py`, `src/memory_manager.py`.

## Requirements

### Requirement: Persistent journey state
The system SHALL store the current journey frame (source, destination, time, time type, mode, optimisation,
awaiting slot, last results) per session in the `journey_state` table and SHALL restore it after a restart.

#### Scenario: Context survives restart
- **WHEN** a journey is planned, the application is restarted and the same session id is used
- **THEN** the stored source, destination and time are returned by `get_state`

### Requirement: Episodic history and audit
The system SHALL store all messages, a snapshot of every journey for which results were shown or that was reset,
and every tool call with arguments, status and latency.

#### Scenario: New journey archives the old one
- **WHEN** `reset_state` is called on a session with a journey
- **THEN** the journey is saved to `journey_history` with status `closed` and the state is emptied
