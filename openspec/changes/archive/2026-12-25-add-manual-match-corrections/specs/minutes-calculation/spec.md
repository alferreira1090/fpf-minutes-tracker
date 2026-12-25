## ADDED Requirements

### Requirement: Goals by players off the pitch
The system SHALL warn when a goal is credited to a club player who was not on the pitch at the goal's minute, and SHALL keep the credit as the report states it. A goal at the minute a player entered or left SHALL NOT raise the warning.

#### Scenario: Scorer still on the bench
- **WHEN** the report credits a goal at 60' to a substitute who enters at 69'
- **THEN** the goal stays credited and a warning names the player and the minute

#### Scenario: Scorer never played
- **WHEN** the report credits a goal to an unused substitute
- **THEN** the same warning is stored

#### Scenario: Goal at the substitution minute
- **WHEN** a goal and the scorer's substitution carry the same minute
- **THEN** no warning is stored
