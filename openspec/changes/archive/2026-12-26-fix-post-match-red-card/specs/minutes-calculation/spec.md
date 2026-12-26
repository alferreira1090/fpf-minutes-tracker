## MODIFIED Requirements

### Requirement: Dismissals
The system SHALL end a dismissed player's playing time at the elapsed time of a red card or double-yellow card and SHALL NOT replace that player on the pitch. Only a dismissal that removes a player who is on the pitch SHALL reduce the expected team minutes.

#### Scenario: Red card
- **WHEN** a player receives a red card at elapsed time 60 in a match with T = 90
- **THEN** that player has 60 minutes and the match reconciliation expects 30 fewer team minutes

#### Scenario: Red card after being substituted
- **WHEN** a player is substituted at elapsed time 60 and receives a red card at 70 in a match with T = 90
- **THEN** that player has 60 minutes and a red card, and the match reconciliation expects the full 11 × T

## ADDED Requirements

### Requirement: Cards shown after the match
The system SHALL record a card that the report places after the match, including its red-card flag or yellow count, SHALL NOT change any player's minutes or the expected team minutes because of it, and SHALL store a warning that names the player when the player is in the tracked club's squad.

#### Scenario: Red card after the final whistle
- **WHEN** a substitute comes on at 58' in a match with T = 84 and the report shows a red card for that player after the match
- **THEN** the player has 26 minutes and a red card, the match reconciles, and a warning names the post-match card

#### Scenario: Duration correction with a post-match card
- **WHEN** the owner corrects the duration of a match that has a post-match card
- **THEN** that card does not cause the correction to be rejected

#### Scenario: Events in other extra blocks
- **WHEN** a report lists a substitution in an extra block that is not the after-match block
- **THEN** it is applied as second-half time and the extra-block warning is stored
