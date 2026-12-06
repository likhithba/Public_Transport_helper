## ADDED Requirements

### Requirement: NVIDIA LLM client
The system SHALL provide `NvidiaLLMClient`, an implementation of the `LLMClient` contract that calls NVIDIA's
OpenAI-compatible endpoint with the model, key and timeout from the environment, and SHALL never raise; every
failure SHALL be reported in the returned `LLMResponse`.

#### Scenario: No API key
- **WHEN** `NVIDIA_API_KEY` is not set
- **THEN** `available()` is false and `complete_json` returns `ok=False` without making a network call

#### Scenario: Endpoint error
- **WHEN** the (stubbed) endpoint raises a timeout or returns HTTP 429
- **THEN** `complete_json` returns `ok=False` with the error text and a measured latency

#### Scenario: Successful call
- **WHEN** the (stubbed) endpoint returns a JSON message
- **THEN** `complete_json` returns `ok=True`, the message text, the model name and a latency in milliseconds

### Requirement: OpenAI-format tool schemas
The tool registry SHALL export every registered tool as an OpenAI function-tool definition with name, description,
JSON-schema parameters and required fields.

#### Scenario: Export matches the registry
- **WHEN** `to_openai_tools()` is called
- **THEN** it returns one entry per registered tool, and `find_routes` lists `source` and `destination` as required strings
