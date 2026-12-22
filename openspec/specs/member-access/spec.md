# member-access Specification

## Purpose

Let the owner grant or revoke individual access to club statistics without handling members' passwords or giving members access to the admin site.

## Requirements

### Requirement: Owner-managed member invitations
Only the owner SHALL be able to invite members, cancel pending invitations, and assign clubs to members. The owner SHALL invite a specific email address and select at least one club. Only the intended recipient with a valid invitation SHALL be able to activate the account and set its password. The system SHALL NOT offer public registration or disclose member passwords to the owner.

#### Scenario: An invited member sets a password
- **WHEN** a recipient accepts a valid invitation for their email address and sets a password
- **THEN** the member can sign in to the members' site without an account with the hosting provider
- **AND** the member can view only the clubs assigned by the owner

#### Scenario: An invitation cannot be used
- **WHEN** a person tries to register without an invitation, use an expired or cancelled invitation, redeem an invitation already used, or redeem an invitation for a different email address
- **THEN** no new member access is granted

#### Scenario: A member resets a password
- **WHEN** an active member completes password recovery using their verified email address
- **THEN** the member can sign in with the new password and the existing club assignments are unchanged

### Requirement: Live club assignments and revocation
The owner SHALL be able to change a member's assigned clubs and revoke that member's access. The system SHALL apply those changes on the member's next protected request, even if the member is already signed in. Signing in again or resetting a password SHALL NOT restore revoked access or assignments.

#### Scenario: The owner removes a club assignment
- **WHEN** the owner removes one club from a signed-in member's assignments
- **THEN** the club is absent from the member's next club listing, and direct page and JSON requests for it return no data
- **AND** the member can still access any remaining assigned clubs

#### Scenario: The owner revokes a member
- **WHEN** the owner revokes a member who is already signed in
- **THEN** that member's next protected page or API request returns no club data, and signing in again does not restore access
