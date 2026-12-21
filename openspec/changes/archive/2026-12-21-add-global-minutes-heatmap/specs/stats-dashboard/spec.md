## MODIFIED Requirements

### Requirement: Global summary
The system SHALL show one row per verified player with minutes per league and combined, goals, yellow cards, appearances and call-ups, and SHALL flag multi-league players.

The player table SHALL show a `#` column immediately before **Jogador**. It SHALL rank players by combined minutes across all leagues, highest first, breaking ties by player name in alphabetical order. Ranks SHALL be consecutive integers starting at 1, with a distinct rank for each row. The initial display SHALL be in ascending rank order. Sorting by another column SHALL NOT change a player's rank.

The table SHALL colour each competition's minutes against the sum of the analysed match durations in that competition, and **Minutos (total)** against the sum of the club's analysed match durations across all competitions. The scale SHALL interpolate from red at zero through amber at half to green at full available minutes, using the same colours as the competition views. The table SHALL retain the exact minutes and provide a legend explaining the colours. A competition cell for a player who was never called up there SHALL show `0` without a heatmap colour, distinct from a red `0` for a player who was called up but played no minutes. Changing the utilization indicator scope SHALL NOT change the table's colours.

#### Scenario: Totals agree with league views
- **WHEN** the global summary is shown
- **THEN** each player's combined minutes equal the sum of that player's minutes in the league views

#### Scenario: Global rank combines leagues
- **WHEN** one player has 60 minutes in each of two leagues and another player has 90 minutes in only one of those leagues
- **THEN** the first player has global rank 1 and the second has global rank 2, even though the second player ranks higher in their shared league

#### Scenario: Sorting preserves global rank
- **WHEN** the user sorts the global table by goals and the top scorer is ranked third by minutes
- **THEN** the top scorer retains rank 3 even when displayed first

#### Scenario: Colours use the available minutes for each scope
- **WHEN** two competitions have 90 and 180 available minutes respectively, and a player has played 90 minutes in each
- **THEN** the first competition cell shows a green `90`, the second an amber `90`, and the player's combined `180` is coloured between amber and green against 270 available minutes

#### Scenario: Zero minutes with and without a call-up
- **WHEN** a player has no call-ups in one competition and was an unused substitute in another
- **THEN** the first competition shows an uncoloured `0` and the second shows a red `0`

#### Scenario: Duration correction updates the scale
- **WHEN** a match duration is corrected and the user reopens the global summary
- **THEN** the affected competition and combined colour scales use the corrected duration, including any corrected stoppage time

#### Scenario: Indicator scope does not filter the heatmap
- **WHEN** the user selects one competition in **Âmbito**
- **THEN** all competition and total minutes cells retain their values and colours
