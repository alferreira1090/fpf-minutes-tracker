## ADDED Requirements

### Requirement: Penalty goals
The system SHALL credit a goal that the report marks as a penalty to the named player, in the same way as any other goal. It SHALL NOT discard other text attached to a scorer's name: a scorer it cannot match to either squad SHALL still produce a warning.

#### Scenario: A player scores a penalty
- **WHEN** a report's goal event names a lineup player followed by the penalty marker `(p)`
- **THEN** that player is credited with the goal and no warning says the scorer is in neither squad

#### Scenario: Penalty and open-play goals by one player
- **WHEN** one player scores a penalty and another goal in the same match
- **THEN** that player is credited with two goals

#### Scenario: Unknown marker after a name
- **WHEN** a goal event names a scorer with other attached text that matches no lineup player
- **THEN** no player is credited and a warning naming the scorer is stored with the match

### Requirement: Player identifiers from saved pages
The system SHALL read a player's FPF identifier from the lineup photo both when the page keeps the original photo address and when the page was saved as a complete web page, where the photo points to a local file named after the identifier. It SHALL NOT derive an identifier from a placeholder image or any other file name, and SHALL NOT fetch any image.

#### Scenario: Saved complete page
- **WHEN** a lineup photo points to a saved local file named after the player's identifier, with or without a file extension or a duplicate-copy number
- **THEN** the player has that identifier

#### Scenario: Same player in both forms
- **WHEN** one report keeps the original photo address and another is a saved complete page for the same player
- **THEN** both belong to one player identified by the same identifier

#### Scenario: Player without a photo
- **WHEN** a lineup entry shows a placeholder or a file whose name is not an identifier
- **THEN** the player has no identifier and is identified by name
