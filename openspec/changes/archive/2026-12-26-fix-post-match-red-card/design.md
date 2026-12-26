## Context

The parser numbers timeline blocks and keeps each block's title. The calculation reads every block after the second as second-half time. Three of the 37 saved reports have a third block: two are titled "1ª parte prolongamento" and hold real in-match events (81', 83'), one is titled "Depois do Jogo" and holds a red card stamped 0'.

## Goals / Non-Goals

**Goals:** post-match cards recorded without time effect; correct expected minutes for dismissals off the pitch; identical results for every other saved report.

**Non-Goals:** see proposal.md - What Changes, out of scope.

## Decisions

- **The parser marks events from a block titled "Depois do Jogo"** (compared ignoring case and accents) with a new `Event.after_match`, default `False`. Alternatives: treating stamp 0' as post-match (a real first-minute card would be lost); treating every extra block as post-match (breaks the two reports with real events there).
- **`after_match` stays out of `corrections._CONTENT`.** Correction fingerprints and already stored corrections are unaffected, and old serialised events load with the default.
- **Only cards are special.** A goal or substitution in that block keeps today's handling, so an implausible page still warns.
- **A post-match card skips the bounds check and the removal step.** It sets `red` or adds a yellow and stores `post_match_card`; `extra_period_blocks` counts only the other extra blocks.
- **Dismissal loss is accumulated at the moment a card removes a player from the pitch**, replacing the after-the-fact test on `red` and `minute_out`, which also matches players who had been substituted.
- **Corrections offer removal only.** The edit form can only express halves 1 and 2, and would turn the card into a minute-0 event.

## Risks / Trade-offs

- [FPF uses a different title for the same thing elsewhere] → it keeps today's behaviour, which is visible as warnings and a reconciliation mismatch.
- [A post-match card given to the wrong player cannot be reassigned] → remove it; accepted until it happens.
- [Matches already stored keep their old figures] → re-upload the report. No production match has a post-match card or a substituted-then-dismissed mismatch today.
