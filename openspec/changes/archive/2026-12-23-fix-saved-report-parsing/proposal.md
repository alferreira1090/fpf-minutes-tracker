## Why

Real reports lose data on import: a penalty goal is credited to nobody because the report writes the scorer with a `(p)` marker, and a page saved as "complete web page" loses every FPF player identifier, leaving identity to names only. Both should be fixed before the 2026/27 reports are uploaded to production, because statistics are computed at import time.

## What Changes

- A goal whose scorer carries the penalty marker is credited to that player, with no "scorer not in either squad" warning.
- The FPF player identifier is read from player photos in saved complete pages, as it already is from pages that keep the original photo address.
- No schema, API or UI change. No new dependency. No backfill: matches already stored change only when uploaded or re-read again.

Out of scope: manual match corrections (a goal missing from a report, substitutions the report records inconsistently), the half-time substitution rule, match-duration corrections, showing penalties separately from other goals, event attribution between two same-named players in one squad, and other scorer markers that no saved report uses.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `match-ingestion`: extraction must credit penalty goals and must keep player identifiers from saved complete pages.

## Impact

- `src/fpf_tracker/domain/parser.py`; synthetic fixtures and tests under `tests/`.
- Identity results change for saved complete pages: players are matched by identifier where they were matched by name. Existing identity rules are unchanged.
- The admin production deployment needs a redeploy. The members' site does not parse reports.
