## ADDED Requirements

### Requirement: Owner-only hosted access
The hosted application SHALL require the owner's authenticated hosting account for all production and preview URLs, including generated URLs. Unauthenticated visitors and other accounts SHALL NOT receive club or player data or be able to change application state. Hosted data responses SHALL NOT be cached by shared caches, and hosted pages SHALL NOT fetch fonts from third parties. Local operation SHALL remain available on localhost without a hosting account.

#### Scenario: Signed-out visitor requests data or submits a change
- **WHEN** a signed-out visitor tries a dashboard or audit page, a JSON endpoint, or an import or correction action on any hosted URL
- **THEN** the request is denied or redirected to sign in before any application data is returned or modified

#### Scenario: Signed-in account has no access grant
- **WHEN** an account other than the owner signs in and requests a hosted page or JSON endpoint
- **THEN** that account cannot access the app's data or actions

#### Scenario: Owner opens the hosted app
- **WHEN** the owner signs in and opens the production dashboard
- **THEN** the owner can use the existing views and import, side confirmation and correction actions without a second sign-in
- **AND** the app does not load fonts from an external service

#### Scenario: Cross-site write
- **WHEN** a different website submits a state-changing request in the owner's browser
- **THEN** the request does not change application state

### Requirement: Hosted environment isolation
Production SHALL start with no clubs, matches or reports and SHALL NOT import data from the local installation. Previews SHALL use storage isolated from production and SHALL be used only with synthetic test data. A hosted deployment without its required storage configuration SHALL NOT fall back to local or temporary storage.

#### Scenario: First production visit
- **WHEN** the owner opens production for the first time and no imports have been made there
- **THEN** the app shows its existing empty state and the local installation's data remains untouched

#### Scenario: Preview imports a test match
- **WHEN** the owner imports a synthetic report in preview
- **THEN** that report and its statistics do not appear in production
