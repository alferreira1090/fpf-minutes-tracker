## ADDED Requirements

### Requirement: Tables scroll with the page
The system SHALL NOT confine any dashboard table to a box of limited height. On wide screens the column headings of a player table SHALL stay in view while the page scrolls through its rows.

#### Scenario: Long squad on a laptop
- **WHEN** a competition table has more players than fit on a 1440 by 800 screen
- **THEN** the page is the only thing that scrolls and the column headings remain visible at the last row

#### Scenario: Wide table on a phone
- **WHEN** a table other than the competition view is wider than a phone screen
- **THEN** it can be moved sideways and shows all its rows without its own vertical scrolling

### Requirement: Matches that fit the screen
On wide screens the competition table SHALL show as many of the most recent matches as fit its width, in date order, and SHALL offer to show every match when some are left out. Totals SHALL always cover every match of the competition, whichever columns are shown.

#### Scenario: Season fits
- **WHEN** all matches fit the width of the screen
- **THEN** all are shown and no control to show more is offered

#### Scenario: Season does not fit
- **WHEN** there are more matches than fit
- **THEN** the oldest are left out, the number of hidden matches is stated and the totals are unchanged

#### Scenario: Showing the whole season
- **WHEN** the user asks to see every match
- **THEN** every match column is shown, the page can be scrolled sideways, and the user can return to the latest matches

### Requirement: Player list on phones
On narrow screens the competition view SHALL replace the table with a list of players in minutes rank order, each showing rank, name, total minutes and percentage of possible minutes, without sideways scrolling. Opening a player SHALL show goals, yellow cards, appearances, call-ups and every match of the competition, newest first, with opponent, date and minutes, distinguishing "not called up", "called up, not used" and "came on as a substitute".

#### Scenario: Browsing on a phone
- **WHEN** a member opens a competition on a screen 390 pixels wide
- **THEN** the players are listed in rank order and the page does not scroll sideways

#### Scenario: Opening a player
- **WHEN** the user opens a player who missed one match, was unused in another and came on in a third
- **THEN** all matches are listed and those three are each shown differently

## MODIFIED Requirements

### Requirement: League view
The system SHALL show, for a league, players as rows and matches as columns (labelled with opponent and date, in date order), with total minutes, percentage of possible minutes, goals, yellow cards, appearances and call-ups per player. Cells SHALL show minutes, and SHALL distinguish "not called up" from "called up, 0 minutes". The per-player totals SHALL come before the match columns. An opponent name too long for its column label SHALL be shortened on screen with the full name still available.

The player table SHALL show a `#` column immediately before **Jogador**. Each league SHALL rank its own players by total minutes played in that league, highest first, breaking ties by player name in alphabetical order. Ranks SHALL be consecutive integers starting at 1, with a distinct rank for each row. The initial display SHALL be in ascending rank order.

On narrow screens the same figures SHALL be presented as the player list described in "Player list on phones"; column sorting applies to the table only.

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

#### Scenario: Totals are visible first
- **WHEN** a user opens a competition table on a wide screen
- **THEN** every player total is visible without scrolling sideways
