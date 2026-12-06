# language-understanding Specification

## Purpose
Input validation, rule-based intent classification and entity extraction (owner: Ramesh).
Code: `src/validators.py`, `src/entity_extractor.py`, `src/intent_classifier.py`.

## Requirements

### Requirement: Entity extraction
The system SHALL extract stops (exact alias or fuzzy match), their source/destination role, unknown place names,
a time with its depart/arrive type, the transport mode and the optimisation preference from one message.

#### Scenario: Typo in a stop name
- **WHEN** the user types "I need to go to whitfeild"
- **THEN** the destination is resolved to Whitefield

#### Scenario: Invalid time
- **WHEN** the user types "at 25:70"
- **THEN** a time error is reported and no time is stored

### Requirement: Intent classification
The system SHALL classify each message into one of the supported intents using weighted rules and entity
evidence, and SHALL treat a short answer to an open question as `provide_info`.

#### Scenario: Answer to a clarification
- **WHEN** the assistant is awaiting the source and the user types "Majestic"
- **THEN** the intent is `provide_info`
