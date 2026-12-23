# match-ingestion Specification

## Purpose
Accept saved FPF match-report pages, extract their content safely and store it so that statistics stay current and every number can be traced to a source file.

## Requirements

### Requirement: Upload of FPF match reports
The system SHALL accept one or more saved FPF match-report HTML files for a chosen club and league label, and SHALL treat the file content strictly as data.

#### Scenario: Several files uploaded at once
- **WHEN** a user uploads three valid match pages for the same club
- **THEN** each match is imported independently and the response reports one outcome per file (imported, updated, needs input, or rejected)

#### Scenario: One bad file does not block the others
- **WHEN** one of several uploaded files is not an FPF match page
- **THEN** that file is rejected with a reason and the remaining files are still imported

### Requirement: Extraction of match content
The system SHALL extract from each report: competition name, match date, home and away clubs, final score, each half's end marker (including stoppage time), starting lineups, substitutes, and the timeline events (goals with running score, substitutions with the player entering and leaving, yellow cards, double-yellow cards, red cards).

#### Scenario: Date and clubs come from the report
- **WHEN** a report titled with two clubs and a date is imported
- **THEN** the stored match uses that date and those clubs, never the file name

#### Scenario: Unrecognised event icon
- **WHEN** the timeline contains an event type the system does not recognise
- **THEN** the event is not counted and a warning naming the event is stored with the match

### Requirement: Identifying the club's side
The system SHALL determine whether the tracked club is the home or away team by matching the club's registered names against the two clubs in the report, and SHALL NOT guess when neither matches.

#### Scenario: Name matches
- **WHEN** the club's registered name equals (ignoring case and accents) one of the two clubs in the report
- **THEN** that side is used

#### Scenario: Name does not match
- **WHEN** neither club in the report matches the registered names
- **THEN** the file is reported as "needs input", the user can pick the side, and may choose to remember the report's spelling as an alias for the club

### Requirement: Idempotent storage and replacement
The system SHALL identify a match by the FPF match identifier when present, otherwise by competition, date and both club names, and SHALL replace rather than duplicate a match that is uploaded again.

#### Scenario: Same match uploaded twice
- **WHEN** the same report is uploaded a second time
- **THEN** the match count does not change, the match is reported as updated, and all statistics derived from it are recomputed

#### Scenario: Different matches with the same file label
- **WHEN** two files both named "J2" describe different dates or clubs
- **THEN** they are stored as two matches

### Requirement: Source traceability
The system SHALL keep each uploaded file's original bytes with its SHA-256 hash and upload time, and SHALL record all parser warnings with the match.

#### Scenario: Audit of a match
- **WHEN** a user opens a match
- **THEN** the source file name, hash, upload time and all stored warnings are visible

### Requirement: Hosted report uploads
The hosted upload view SHALL let the owner select up to 50 reports at once and accept files up to 5 MiB each, retaining the chosen competition label and one outcome per file. A file exceeding the supported size, or an interrupted transfer, SHALL NOT prevent valid reports in the same selection from being imported. Partial transfers SHALL NOT create matches and SHALL expire if left unfinished.

#### Scenario: Upload exceeds a single request's capacity
- **WHEN** the owner submits valid reports whose combined size exceeds the host's per-request limit, including a valid report of 5 MiB
- **THEN** each supported report is processed and reported independently without the batch being rejected for its total size

#### Scenario: One file is too large or fails to transfer
- **WHEN** one selected file exceeds 5 MiB or its transfer fails while other selected reports are valid
- **THEN** that file has a clear outcome and can be selected again, and the other files can still be imported

### Requirement: Hosted match and source persistence
The hosted app SHALL keep match facts, identity audit records and original report bytes available across requests, function instances and redeployments. A successful import or update SHALL commit complete match and participation facts, with no duplicate match on re-upload. Reports awaiting a side selection SHALL be available to complete that selection across requests. Stored sources SHALL be private and used as data only.

#### Scenario: Confirm the club side after a new instance starts
- **WHEN** a report needs side confirmation and the next request reaches a new instance
- **THEN** the owner can confirm the side without re-uploading the report

#### Scenario: Correct or clear a duration after redeployment
- **WHEN** the owner corrects or clears an existing match duration after redeployment
- **THEN** the original report is available and the match and player statistics are recomputed without losing their source traceability

#### Scenario: Re-upload replaces hosted facts
- **WHEN** the owner re-uploads an existing match, including overlapping requests for the same match
- **THEN** there is one match with one complete set of participation and identity audit records and any existing duration correction remains in effect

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
