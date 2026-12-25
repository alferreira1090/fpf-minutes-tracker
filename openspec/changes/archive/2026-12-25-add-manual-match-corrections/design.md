## Context

See `proposal.md` - Why. A match is computed from the stored report by `compute_match(parsed, side, override)` on import and on every duration correction; events are not stored. Stored facts (`matches`, `participations`) are rewritten on each computation, and only the duration override is carried over. SQLite creates its schema with `CREATE TABLE IF NOT EXISTS` and has no column migrations; PostgreSQL uses numbered migrations. The members' site reads fixed columns through database functions and has no match page.

## Goals / Non-Goals

**Goals:**

- One calculation path: corrections change the events fed to it, never its results.
- Correct existing production matches without re-uploading them.

**Non-Goals:**

- Storing report events, editing lineups, or a general event editor.

## Decisions

- **Correct events, not totals.** Overriding a player's minutes or goals was rejected: entry and exit times would contradict it and reconciliation would mean nothing.
- **One shape for every correction:** an optional *target* (a copy of the report event it replaces: type, period, minute, added time, names, running score) and an optional *replacement* event. Add has no target, remove has no replacement. Targets are matched by content, the first unclaimed equal event. Indexes were rejected because a parser change can reorder events.
- **A pure function applies corrections to `ParsedMatch` before `compute_match`.** Replacement events are marked as corrected and placed at their own time, after report events with the same stamp. Unlike report events, a corrected event that cannot apply raises `MatchDataError`, so the existing transaction rolls back.
- **Engine rules only corrected events need:** a substitution without an incoming player; a goal without a running score or minute that increments the club's and the player's goals; a yellow card without a minute. Changing a report goal keeps its running score and changes only the scorer. Report events keep today's behaviour.
- **Separate table `match_corrections(match_id, fingerprint, items, updated_at)`**, one row per match, deleted with its match. A column on `matches` was rejected: existing SQLite databases would need an `ALTER TABLE` path that does not exist.
- **A content fingerprint decides whether corrections still apply:** a hash of squads (side, number, name), events, period ends and score. The file hash was rejected: saving the same page twice gives different bytes. Re-applying whatever still matches was rejected: an added card or goal may now be in the report and would count twice. Held state is "stored fingerprint differs from the parsed one", so no extra flag is needed.
- **Every recalculation goes through one helper** in `IngestService` that reads duration override and corrections together, so import, side confirmation, duration correction and correction edits cannot diverge. It runs under the existing per-club lock.
- **The match page lists events by parsing the stored report on view.** Only events involving the club are offered. Plain server-rendered forms post to `/matches/{id}/corrections...`; the hosted origin check already covers them.
- **The off-pitch goal warning is checked after the simulation** against each player's final interval, inclusive at both ends, so the order of same-minute events cannot cause false warnings.

## Risks / Trade-offs

- A parser fix changes the fingerprint of unchanged reports → corrections are held and visible for review rather than applied wrongly.
- While held, members see the uncorrected numbers → the upload outcome and match list say so at once.
- Manual input can be wrong → validation against the match, visible side by side with the report, removable.
- A substitution with no incoming player leaves the match unreconciled → intended; the difference is real.

## Migration Plan

Apply migration `004` to the preview database, verify there with synthetic data, then migrate production and redeploy the admin project. The new table is additive, so rolling back the deployment leaves stored facts as last computed; a later import or duration correction on the old code would recompute that match without its corrections, and redeploying restores them on the next recalculation. Stored matches gain the off-pitch warning only when recalculated.
