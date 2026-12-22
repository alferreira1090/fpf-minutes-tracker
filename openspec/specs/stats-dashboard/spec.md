# stats-dashboard Specification

## Purpose
Show the club's statistics in the browser as the Excel tracker did: one view per league, a global summary and the utilization indicators, with an audit page for each match.

## Requirements

### Requirement: Club overview and navigation
The system SHALL list the registered clubs with their leagues, number of matches and last update, and SHALL lead from each club to its league views, global summary, matches list and upload page. The interface text SHALL be in European Portuguese.

#### Scenario: Empty state
- **WHEN** no match has been uploaded
- **THEN** the overview invites the user to upload the first match report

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

### Requirement: Club indicator block
The system SHALL show both club utilization indicators for a selected scope (all leagues or one league) with result, numerator, denominator and a short definition, stating that unused substitutes are included.

#### Scenario: Scope switch
- **WHEN** the user selects a single league
- **THEN** both indicators are recomputed for that league only

### Requirement: Match audit page
The system SHALL show for each match the header data, duration breakdown (nominal, stoppage, total, and any correction), per-player minutes with status and entry/exit times, the reconciliation result, all warnings, and a form to correct the duration.

#### Scenario: Warnings visible
- **WHEN** a match was imported with warnings
- **THEN** the match list marks it and the audit page lists every warning

### Requirement: Machine-readable access
The system SHALL expose the league view, global summary and indicators as JSON under an `/api` path with the same figures as the pages.

#### Scenario: API matches page
- **WHEN** the JSON for a league is requested
- **THEN** every total equals the value shown in the league view

### Requirement: Personal-data safeguards
The system SHALL by default accept connections only from the local machine, SHALL escape all report-derived text when rendering, and SHALL NOT load third-party analytics.

#### Scenario: Hostile content in a report
- **WHEN** a report contains markup or script in a player name
- **THEN** it is displayed as text and never executed

### Requirement: Owner-only hosted access
The hosted admin deployment SHALL require the owner's authenticated hosting account on all production and preview admin URLs, including generated URLs. Unauthenticated visitors and accounts other than the owner SHALL NOT receive club or player data from the admin deployment or change its application state. The separate members' deployment SHALL require an active invited member account for access to statistics. Hosted data responses SHALL NOT be cached by shared caches, and hosted pages SHALL NOT fetch fonts from third parties. Local operation SHALL remain available on localhost without a hosting account.

#### Scenario: Signed-out visitor requests data or submits a change
- **WHEN** a signed-out visitor tries a dashboard or audit page, a JSON endpoint, or an import or correction action on any hosted URL
- **THEN** the request is denied or redirected to sign in before any application data is returned or modified

#### Scenario: Signed-in account has no access grant
- **WHEN** an account other than the owner requests a hosted admin page or JSON endpoint, or a signed-in account without an active membership requests a members' page or JSON endpoint
- **THEN** that account cannot access the deployment's data or actions

#### Scenario: Owner opens the hosted app
- **WHEN** the owner signs in with their hosting account and opens the production admin dashboard
- **THEN** the owner can use the existing views and import, side confirmation and correction actions without a second sign-in
- **AND** the app does not load fonts from an external service

#### Scenario: Cross-site write
- **WHEN** a different website submits a state-changing request in the owner's browser
- **THEN** the request does not change application state

### Requirement: Hosted environment isolation
Production SHALL start with no clubs, matches or reports and SHALL NOT import data from the local installation. The admin and members' production deployments SHALL use the same production statistics. Previews SHALL use storage and member accounts isolated from production and SHALL be used only with synthetic test data. A hosted deployment without its required storage configuration SHALL NOT fall back to local or temporary storage.

#### Scenario: First production visit
- **WHEN** the owner opens production for the first time and no imports have been made there
- **THEN** the app shows its existing empty state and the local installation's data remains untouched

#### Scenario: Preview imports a test match
- **WHEN** the owner imports a synthetic report in preview
- **THEN** that report and its statistics do not appear in production

#### Scenario: The owner updates production statistics
- **WHEN** the owner imports a match or corrects its duration on the production admin deployment
- **THEN** an assigned member sees the updated statistics on the next request to the production members' deployment without a separate import

#### Scenario: A preview account tries production
- **WHEN** a user with only a preview member account tries to access production statistics
- **THEN** the request returns no production data

### Requirement: Read-only statistics for assigned clubs
The members' deployment SHALL list only clubs assigned to the signed-in member and SHALL apply that same restriction to each club overview, competition view, global summary, utilization indicator and corresponding JSON request. Members SHALL NOT access admin functions, match audits, identity views, original reports, or match-data changes on any hosted URL.

#### Scenario: A member navigates to an assigned club
- **WHEN** an active member opens the club list and the statistics for an assigned club
- **THEN** the members' site shows only assigned clubs and returns the same statistics as the corresponding admin views and JSON for that club

#### Scenario: A member substitutes another club identifier
- **WHEN** a member requests a page or JSON endpoint for a club not assigned to them, including by following a direct URL
- **THEN** the request returns no club or player data and does not disclose whether the unassigned club exists

#### Scenario: A member attempts an owner-only action
- **WHEN** a member requests an audit or identity page, starts or completes an upload, confirms a side, creates a club, or sets or clears a duration correction
- **THEN** the request returns no owner-only data and modifies no club or match data
