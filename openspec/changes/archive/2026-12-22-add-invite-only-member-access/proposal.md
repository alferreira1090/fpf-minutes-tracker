## Why

FPF Minutos is currently accessible only to its owner. The owner needs to share club statistics with selected people without giving them a Vercel account, access to other clubs, or the ability to change match data.

## What Changes

- Keep the existing admin deployment protected by the owner's Vercel login. Club management, report uploads, side confirmation and duration corrections remain owner-only.
- Add a separate members' deployment with no public registration. The owner selects who to invite and which clubs they can view. Invitees set and reset their own passwords; the owner never handles them.
- Give members read-only access to the assigned clubs' dashboards and corresponding JSON. Enforce club access on every protected request. Members cannot access the admin site, audit and identity pages, original reports, or match-data write actions.
- Let the owner change club assignments and revoke access, including for members already signed in.
- Use the existing production statistics for both sites without copying reports or granting the members' deployment write access to match data. Keep previews on separate storage with synthetic data only and leave local operation unchanged.
- Out of scope: member editing roles, public registration, shared credentials, changes to statistics or report processing, and changes to the admin site's sign-in.

## Capabilities

### New Capabilities

- `member-access`: Owner-managed invitations, password setup and recovery, club assignments, and revocation for individual members.

### Modified Capabilities

- `stats-dashboard`: Preserve owner-only admin access while allowing authenticated members to read the statistics and JSON of clubs assigned to them.

## Impact

- Hosted dashboard routes, API authorization, and navigation need separate admin and member behavior; existing import and correction flows remain on the admin deployment.
- The deployment needs separate Vercel projects, database credentials and access grants for each surface, and a managed identity provider for member passwords and sessions. The existing admin deployment stays protected throughout rollout.
- Production and preview must be verified separately before sharing the members' site, including direct requests to JSON endpoints and attempts to access unassigned clubs.
