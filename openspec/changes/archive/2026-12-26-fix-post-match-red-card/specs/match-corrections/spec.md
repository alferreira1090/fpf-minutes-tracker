## ADDED Requirements

### Requirement: Post-match cards in corrections
The system SHALL show a card from the after-match block as shown after the match rather than with a half and minute, and SHALL let the owner remove it but not change its player or time.

#### Scenario: Removing a post-match card
- **WHEN** the owner removes a post-match card
- **THEN** the card no longer counts for that player and no minutes change

#### Scenario: Listed for correction
- **WHEN** the owner opens the correction list of a match with a post-match card
- **THEN** the card reads as after the match and no edit form is offered for it
