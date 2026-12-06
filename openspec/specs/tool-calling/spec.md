# tool-calling Specification

## Purpose
L4 tool registry: named tools with argument schemas, intent-driven invocation and an audit log.
Code: `src/tool_registry.py` (owner: Likhith).

## Requirements

### Requirement: Registered tools with schema checks
The system SHALL execute tools only through `ToolRegistry.call`, which SHALL check required arguments and types,
contain exceptions as failed results and log every call to SQLite.

#### Scenario: Tool exception is contained
- **WHEN** a tool raises an exception during a call
- **THEN** the call returns `ok=False` with the error and a `tool_calls` row with status `error` is written
