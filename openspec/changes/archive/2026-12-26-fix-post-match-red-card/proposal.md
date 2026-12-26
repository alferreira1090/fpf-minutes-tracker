## Why

A card in a report's "Depois do Jogo" (after the match) block is read as minute 0. In the SC Braga 28/11 report this gives a substitute who came on at 58' zero minutes instead of 26 and breaks the match reconciliation. The same calculation also expects too few team minutes when a player is sent off after having been substituted.

## What Changes

- A card shown after the match stays recorded (yellow count, red flag) and no longer changes anyone's playing time.
- Such a card no longer raises the "outside the match" or "extra blocks" warnings, no longer makes a duration correction fail, and carries its own warning instead.
- A dismissal only reduces the expected team minutes when it removes a player who was on the pitch.
- On the match page, a post-match card reads "depois do jogo" and can be removed, not re-timed.

Out of scope:

- Matches whose reports record no substitutions (the national Sub-15 competitions).
- Re-timing or reassigning a post-match card by manual correction.
- Recalculating matches already stored; re-uploading a report applies the fix.
- Creating or loading the SC Braga club.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `minutes-calculation`: cards after the final whistle, and dismissals of players already off the pitch.
- `match-corrections`: how post-match cards appear and what can be done with them.

## Impact

- `src/fpf_tracker/domain/{models,parser,minutes}.py`
- Correction view and match templates, and the warning titles in `src/fpf_tracker/web/`
- No database migration and no new dependency. Both sites are redeployed because warning titles are shared.
