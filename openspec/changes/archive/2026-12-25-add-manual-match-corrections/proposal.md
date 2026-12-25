## Why

FPF reports are sometimes wrong: a substitution names a starter as coming on, two substitutions are scrambled, a result has no goal events, or a goal is credited to a player who is still on the bench. The owner often knows what happened but can only correct the match duration, so call-up statistics stay wrong. The same app also stays silent about goals credited to players who were not on the pitch.

## What Changes

- The owner can correct what happened in a match: add, change or remove a substitution, a goal credit or a card of the tracked club. Statistics are recalculated with the existing rules.
- A substitution may record that a player left without saying who came on.
- A correction that does not fit the match (player not on the bench or not on the pitch, more goals than the published score) is rejected and nothing changes.
- The report file is never altered. Each match shows its corrections next to what the report says, and each can be removed.
- Corrections survive a re-upload of the same content. If the report's content changed, they are held, not applied, until the owner applies or discards them.
- New warning: a goal credited to a player who was not on the pitch at that minute.

Out of scope: the half-time substitution rule (the owner confirmed these substitutions happen at half-time), match duration (the existing correction covers it), editing lineups or squad numbers, opponent events, choosing between two same-named players in one squad, bulk or file-based corrections, a history of removed corrections, and showing correction details to members.

## Capabilities

### New Capabilities

- `match-corrections`: owner corrections of a match's events, their validation, visibility and persistence across re-uploads.

### Modified Capabilities

- `minutes-calculation`: goals credited to players who were not on the pitch must raise a warning.

## Impact

- `domain/` (applying corrections before the calculation, corrected-event handling, new warning), `services/ingest.py`, `storage/` (new table, SQLite and PostgreSQL migration), the admin match and match-list pages and routes, upload outcome messages.
- Members see corrected statistics without any change to the members' site or its database role.
- Production needs a database migration and an admin redeploy.
