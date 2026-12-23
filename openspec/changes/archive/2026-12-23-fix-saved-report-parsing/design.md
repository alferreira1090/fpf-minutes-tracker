## Context

See `proposal.md` - Why. The parser takes a goal's scorer text verbatim and reads player identifiers only from the original photo path (`/Player/Logo/<id>`). Saving a complete web page rewrites that path to `./<page>_files/<id>`.

Audit of the locally saved reports (64 files with lineups, 2026-12-23):

- The only scorer marker is `(p)`, on two goals. Own goals use their own icon and carry no marker.
- Saved photo files are named with seven-digit numbers; players without a photo show `default-avatar.png`.
- All 16 players seen in both forms in the tracked club's reports have a file name equal to their identifier, and no number belongs to two different names.
- Two reports from other clubs list two same-named players with different identifiers in one squad, so name-only identity can merge different people.

## Goals / Non-Goals

**Goals:**

- Both fixes stay inside the parser, so import and duration correction pick them up without further changes.

**Non-Goals:**

- Backfilling stored matches.
- Changing identity resolution or event attribution rules.
- Formats other than saved HTML (for example Safari web archives).

## Decisions

- **Remove only a trailing `(p)` from the scorer.** Stripping any bracketed suffix would hide a marker we have never seen, which might mean something else; an unknown one keeps producing the existing warning.
- **Accept a saved identifier only from a player photo inside a `_files/` folder whose whole name is digits**, optionally followed by a `(n)` copy number and an extension. Taking any digits from the address was rejected: it would read identifiers from unrelated assets. Asking the owner to save pages differently was rejected: existing files would stay without identifiers.

## Risks / Trade-offs

- A browser names saved photos some other way → no identifier; the player is matched by name, as today.
- A numeric file name that is not the player's identifier would split or join players → limited to the lineup photo, and conflicting identifiers for one name appear under "homonyms" in the identity audit.
- Two same-named players in one squad are now stored as two players, but goals, cards and substitutions are still attributed by name with the existing warning.

## Migration Plan

Redeploy the admin project to production; no database migration. Upload reports after the deploy. A match already uploaded is fixed by uploading it again, which replaces it. Rollback: promote the previous deployment; matches imported with the fix stay valid.
