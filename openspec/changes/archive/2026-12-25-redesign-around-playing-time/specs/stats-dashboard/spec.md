## ADDED Requirements

### Requirement: Players short of playing time
The club overview SHALL lead with the players who have played least, ordered by total minutes across all the club's competitions, fewest first, ties broken by name. It SHALL show the ten with the fewest minutes, or every player when there are fewer, each with total minutes and, for every competition that called them up, the minutes and call-ups there. It SHALL lead to the full list in the same order.

#### Scenario: Playing in another age group
- **WHEN** a player has 0 minutes in Sub-15 and 180 in Sub-16, and another has 60 minutes in Sub-15 only
- **THEN** the second player is listed before the first, and each competition's minutes and call-ups are shown

#### Scenario: Following the full list
- **WHEN** the user asks for every player from the overview
- **THEN** the total page opens with the fewest minutes first

### Requirement: Fewest minutes first
The competition view and the total page SHALL let the user order players by minutes, fewest first or most first, with most first as the default. Each player SHALL keep their most-minutes rank in either order. The choice SHALL work on phones and without scripting.

#### Scenario: Reversing the order
- **WHEN** the user chooses fewest first
- **THEN** the players with the least minutes come first, keeping their rank numbers

### Requirement: Playing-time timeline
Where one appearance is shown, on the competition view and the match audit page, the system SHALL draw the match as a bar from kick-off to full time, filled over the stretch the player was on the pitch, and SHALL give the minutes as a number. The expanded player list on phones SHALL also mark half-time and state the entry and exit minutes. Not called up, called up but not used, and played SHALL be distinguishable without relying on colour, and the same facts SHALL be available to assistive technology as text.

#### Scenario: Starter replaced
- **WHEN** a starter leaves at minute 45 of a 90-minute match
- **THEN** the bar is filled over its first half and reads 45

#### Scenario: Substitute comes on
- **WHEN** a substitute comes on at minute 60 of a 90-minute match and finishes it
- **THEN** the bar is filled over its last third and reads 30

#### Scenario: Unused and not called up
- **WHEN** a player was an unused substitute in one match and absent from another
- **THEN** the first shows an empty match bar with 0 and the second shows no match bar

### Requirement: Total page on phones
On narrow screens the total page SHALL replace its table with a list of players showing rank, name and total minutes, without sideways scrolling. Opening a player SHALL show goals, yellow cards, appearances, call-ups and the minutes and call-ups in each competition.

#### Scenario: Browsing the total on a phone
- **WHEN** a member opens the total page on a screen 390 pixels wide
- **THEN** each row shows the player's total minutes and the page does not scroll sideways

### Requirement: Consistent visual language
Every page of both sites SHALL use a light theme and typefaces delivered by the application itself. In player figures red and yellow SHALL denote red and yellow cards only, and low playing time SHALL NOT be marked with warning colours. Text SHALL have a contrast of at least 4.5:1, and marks needed to read a figure or tell states apart at least 3:1. Dates SHALL be shown as dd/mm/yyyy.

#### Scenario: Little playing time
- **WHEN** a player has played 0 of 90 minutes
- **THEN** the figure is shown in the same colours as any other player's

#### Scenario: A device without the typeface installed
- **WHEN** a page is opened on such a device
- **THEN** it shows the application's typeface, loaded from the application itself

### Requirement: Competition view
The system SHALL show, for a league, players as rows and matches as columns (labelled with opponent and date, in date order), with total minutes, percentage of possible minutes, goals, yellow cards, appearances and call-ups per player. Cells SHALL show minutes with the match timeline, and SHALL distinguish "not called up" from "called up, 0 minutes". The per-player totals SHALL come before the match columns. An opponent name too long for its column label SHALL be shortened on screen with the full name still available.

The player table SHALL show a `#` column immediately before **Jogador**. Each league SHALL rank its own players by total minutes played in that league, highest first, breaking ties by player name in alphabetical order. Ranks SHALL be consecutive integers starting at 1, with a distinct rank for each row. The initial display SHALL be in ascending rank order unless the user chose fewest minutes first.

On narrow screens the same figures SHALL be presented as the player list described in "Player list on phones"; column sorting applies to the table only.

#### Scenario: Unused substitute vs. not called up
- **WHEN** a player was an unused substitute in one match and absent from another
- **THEN** the first cell shows 0 over an empty match bar and the second shows a dash

#### Scenario: Sorting
- **WHEN** the user clicks a sortable column header
- **THEN** the rows are sorted by that column and each player keeps their minutes rank

#### Scenario: Equal minutes in a league
- **WHEN** two players have 90 minutes in the league and a third player has 60 minutes
- **THEN** the two players with 90 minutes are numbered 1 and 2 in alphabetical order and the third player is numbered 3, regardless of minutes played in other leagues

#### Scenario: Totals are visible first
- **WHEN** a user opens a competition table on a wide screen
- **THEN** every player total is visible without scrolling sideways

### Requirement: Club-wide totals
The system SHALL show one row per verified player with minutes per league and combined, goals, yellow cards, appearances, call-ups and the number of competitions they appear in.

The player table SHALL show a `#` column immediately before **Jogador**. It SHALL rank players by combined minutes across all leagues, highest first, breaking ties by player name in alphabetical order. Ranks SHALL be consecutive integers starting at 1, with a distinct rank for each row. The initial display SHALL be in ascending rank order unless the user chose fewest minutes first. Sorting by another column SHALL NOT change a player's rank.

The table SHALL show each competition's minutes as a proportion of the sum of the analysed match durations in that competition, and **Minutos (total)** as a proportion of the sum across all competitions, keeping the exact minutes. A competition cell for a player who was never called up there SHALL show a dash, distinct from `0` for a player who was called up but played no minutes. Changing the utilization indicator scope SHALL NOT change the table.

#### Scenario: Totals agree with league views
- **WHEN** the global summary is shown
- **THEN** each player's combined minutes equal the sum of that player's minutes in the league views

#### Scenario: Global rank combines leagues
- **WHEN** one player has 60 minutes in each of two leagues and another player has 90 minutes in only one of those leagues
- **THEN** the first player has global rank 1 and the second has global rank 2, even though the second player ranks higher in their shared league

#### Scenario: Sorting preserves global rank
- **WHEN** the user sorts the global table by goals and the top scorer is ranked third by minutes
- **THEN** the top scorer retains rank 3 even when displayed first

#### Scenario: Proportions use the available minutes for each scope
- **WHEN** two competitions have 90 and 180 available minutes and a player has played 90 minutes in each
- **THEN** the first is shown as all of its time, the second as half, and the combined 180 as two thirds

#### Scenario: Zero minutes with and without a call-up
- **WHEN** a player has no call-ups in one competition and was an unused substitute in another
- **THEN** the first competition shows a dash and the second shows `0`

#### Scenario: Duration correction updates the proportions
- **WHEN** a match duration is corrected and the user reopens the global summary
- **THEN** the affected competition and combined proportions use the corrected duration, including any corrected stoppage time

#### Scenario: Indicator scope does not filter the table
- **WHEN** the user selects one competition in **Âmbito**
- **THEN** all competition and total minutes cells are unchanged

## MODIFIED Requirements

### Requirement: Match audit page
The system SHALL show for each match the header data, duration breakdown (nominal, stoppage, total, and any correction), per-player minutes with status and entry/exit times, the reconciliation result, all warnings, and a form to correct the duration. The players SHALL come before the forms that change the match.

#### Scenario: Warnings visible
- **WHEN** a match was imported with warnings
- **THEN** the match list marks it and the audit page lists every warning

#### Scenario: Opening a match
- **WHEN** the owner opens a match audit page
- **THEN** the player table appears above the duration correction form

### Requirement: Player list on phones
On narrow screens the competition view SHALL replace the table with a list of players, each showing rank, name, total minutes, percentage of possible minutes, matches played out of those analysed, and a strip with one match timeline per match in date order, without sideways scrolling. At least five players SHALL be visible without scrolling on a screen 390 by 844 pixels. Opening a player SHALL show goals, yellow cards, appearances, call-ups and every match of the competition, newest first, with opponent, date and minutes, distinguishing "not called up", "called up, not used" and "came on as a substitute".

#### Scenario: Browsing on a phone
- **WHEN** a member opens a competition on a screen 390 pixels wide
- **THEN** the players are listed in the chosen order and the page does not scroll sideways

#### Scenario: Opening a player
- **WHEN** the user opens a player who missed one match, was unused in another and came on in a third
- **THEN** all matches are listed and those three are each shown differently

## REMOVED Requirements

### Requirement: League view
**Reason**: Replaced by "Competition view", which shows match timelines instead of a red-amber-green scale.
**Migration**: None; the same figures and ranking remain at the same address.

### Requirement: Global summary
**Reason**: Replaced by "Club-wide totals", which shows proportions and dashes instead of heat colours.
**Migration**: None; the same figures and ranking remain at the same address.
