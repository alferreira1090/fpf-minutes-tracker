## MODIFIED Requirements

### Requirement: League view
The system SHALL show, for a league, players as rows and matches as columns (labelled with opponent and date, in date order), with total minutes, percentage of possible minutes, goals, yellow cards, appearances and call-ups per player. Cells SHALL show minutes, and SHALL distinguish "not called up" from "called up, 0 minutes".

The player table SHALL show a `#` column immediately before **Jogador**. Each league SHALL rank its own players by total minutes played in that league, highest first, breaking ties by player name in alphabetical order. Ranks SHALL be consecutive integers starting at 1, with a distinct rank for each row. The initial display SHALL be in ascending rank order.

#### Scenario: Colour scale per match
- **WHEN** a match lasted T minutes
- **THEN** a cell is coloured red at 0 minutes, amber at T/2 and green at T, interpolated between, and total minutes use a scale based on total possible minutes

#### Scenario: Unused substitute vs. not called up
- **WHEN** a player was an unused substitute in one match and absent from another
- **THEN** the first cell shows 0 with an "unused substitute" marker and the second shows a dash

#### Scenario: Sorting
- **WHEN** the user clicks a sortable column header
- **THEN** the rows are sorted by that column and each player keeps their minutes rank

#### Scenario: Equal minutes in a league
- **WHEN** two players have 90 minutes in the league and a third player has 60 minutes
- **THEN** the two players with 90 minutes are numbered 1 and 2 in alphabetical order and the third player is numbered 3, regardless of minutes played in other leagues

### Requirement: Global summary
The system SHALL show one row per verified player with minutes per league and combined, goals, yellow cards, appearances and call-ups, and SHALL flag multi-league players.

The player table SHALL show a `#` column immediately before **Jogador**. It SHALL rank players by combined minutes across all leagues, highest first, breaking ties by player name in alphabetical order. Ranks SHALL be consecutive integers starting at 1, with a distinct rank for each row. The initial display SHALL be in ascending rank order. Sorting by another column SHALL NOT change a player's rank.

#### Scenario: Totals agree with league views
- **WHEN** the global summary is shown
- **THEN** each player's combined minutes equal the sum of that player's minutes in the league views

#### Scenario: Global rank combines leagues
- **WHEN** one player has 60 minutes in each of two leagues and another player has 90 minutes in only one of those leagues
- **THEN** the first player has global rank 1 and the second has global rank 2, even though the second player ranks higher in their shared league

#### Scenario: Sorting preserves global rank
- **WHEN** the user sorts the global table by goals and the top scorer is ranked third by minutes
- **THEN** the top scorer retains rank 3 even when displayed first
