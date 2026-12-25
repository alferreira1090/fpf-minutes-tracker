## ADDED Requirements

### Requirement: Playing time on the overview
The club overview SHALL lead with every player, ordered by total minutes across all the club's competitions, most first by default, ties broken by name. It SHALL show each player's total minutes and, for every competition that called them up, the minutes and call-ups there. It SHALL let the user order the list fewest first or most first, without scripting.

#### Scenario: Default order
- **WHEN** a player has 180 minutes across two competitions and another has 90 in one
- **THEN** the first is listed before the second, and each competition's minutes and call-ups are shown

#### Scenario: Looking for who played least
- **WHEN** the user chooses fewest first
- **THEN** the players with the least minutes come first and every player is still listed

## REMOVED Requirements

### Requirement: Players short of playing time
**Reason**: Replaced by "Playing time on the overview", which lists every player and defaults to most minutes first.
**Migration**: Choose "Menos minutos" on the overview to see the least played first.
