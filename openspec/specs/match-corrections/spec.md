# match-corrections Specification

## Purpose
Let the owner state what actually happened in a match when the FPF report is wrong or incomplete, without altering the report and without losing traceability.

## Requirements

### Requirement: Owner corrections of match events
The system SHALL let the owner add, change or remove substitutions, goal credits and yellow or red cards of the tracked club's players in one match, and SHALL recalculate the match with the same rules used for report events, including the half-time substitution rule. Players SHALL be chosen from that match's squad. A substitution SHALL name the player who left and MAY leave the player who came on unrecorded. A minute SHALL be required for substitutions and red cards and optional for added goals and yellow cards.

#### Scenario: Wrong substitute
- **WHEN** a report names a starter as coming on and the owner changes that substitution to name a bench player
- **THEN** the leaving player's minutes end at that time, the named player gets the remaining minutes and the warning about the unfit substitution disappears

#### Scenario: Substitute not recorded
- **WHEN** the owner records that a player left at a minute without saying who came on
- **THEN** that player's minutes end there, nobody else gains minutes and the match shows the team total as not reconciled with its difference

#### Scenario: Goal with no event in the report
- **WHEN** the published score shows a club goal that no report event covers and the owner adds it for a player without a minute
- **THEN** the player is credited with the goal

#### Scenario: Goal credited to the wrong player
- **WHEN** the owner changes the scorer of a report goal to another squad player, or to no club player
- **THEN** the credit moves or is removed and the score progression of the match is unchanged

#### Scenario: Card missing from the report
- **WHEN** the owner adds a red card for a player on the pitch
- **THEN** that player's minutes end at the card's time and the reconciliation expects correspondingly fewer team minutes

### Requirement: Corrections must fit the match
The system SHALL reject a correction that cannot be applied to the match, SHALL name the reason and SHALL leave the stored match unchanged.

#### Scenario: Impossible substitution
- **WHEN** a correction brings on a player who is not on the bench, or takes off a player who is not on the pitch, at that time
- **THEN** it is rejected

#### Scenario: More goals than the score
- **WHEN** adding a goal would credit the club with more goals than its published score
- **THEN** it is rejected

#### Scenario: Scorer not on the pitch
- **WHEN** a corrected goal with a known minute names a player who was not on the pitch at that minute
- **THEN** it is rejected

#### Scenario: Ambiguous player
- **WHEN** a correction names a player whose name appears twice in the club's squad
- **THEN** it is rejected

#### Scenario: Outside the match
- **WHEN** a correction's time, or a later duration correction, would put a corrected event outside the match
- **THEN** the change is rejected

### Requirement: Corrections stay visible and reversible
The system SHALL keep the uploaded report unchanged, SHALL show each correction of a match together with what the report said, SHALL mark corrected matches in the match list, and SHALL let the owner remove any correction.

#### Scenario: Removing a correction
- **WHEN** the owner removes a correction
- **THEN** the match is recalculated as if it had never been made

#### Scenario: Removing a correction another depends on
- **WHEN** removing a correction would leave another correction that no longer fits
- **THEN** the removal is rejected with the reason

### Requirement: Corrections across re-uploads
The system SHALL keep a match's corrections when it is uploaded again. It SHALL apply them while the report's squads, events, period ends and score are unchanged, and SHALL otherwise hold them without applying until the owner applies or discards them.

#### Scenario: Same content uploaded again
- **WHEN** a corrected match is uploaded again with the same content, even if the file's bytes differ
- **THEN** the corrections remain applied

#### Scenario: Report changed
- **WHEN** a corrected match is uploaded again and its events differ
- **THEN** the statistics follow the new report, the upload outcome and the match say that corrections are waiting for review, and nothing is counted twice

#### Scenario: Applying held corrections
- **WHEN** the owner applies held corrections and all of them still fit the new report
- **THEN** they take effect

#### Scenario: Held corrections that no longer fit
- **WHEN** the owner applies held corrections and one refers to a report event that no longer exists or no longer fits
- **THEN** none is applied, the reason is shown and the owner can discard them individually or together

### Requirement: Only the owner corrects
The system SHALL offer correction views and actions only to the owner. Members SHALL see the resulting statistics and no correction details.

#### Scenario: Member attempts a correction
- **WHEN** a member requests a correction view or action
- **THEN** the request is refused

### Requirement: Post-match cards in corrections
The system SHALL show a card from the after-match block as shown after the match rather than with a half and minute, and SHALL let the owner remove it but not change its player or time.

#### Scenario: Removing a post-match card
- **WHEN** the owner removes a post-match card
- **THEN** the card no longer counts for that player and no minutes change

#### Scenario: Listed for correction
- **WHEN** the owner opens the correction list of a match with a post-match card
- **THEN** the card reads as after the match and no edit form is offered for it
