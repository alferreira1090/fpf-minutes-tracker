## MODIFIED Requirements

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

## ADDED Requirements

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
