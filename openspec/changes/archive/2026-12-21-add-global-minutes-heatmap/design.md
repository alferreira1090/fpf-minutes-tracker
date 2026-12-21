## Context

See [proposal.md](proposal.md) for motivation and the [dashboard spec delta](specs/stats-dashboard/spec.md) for behaviour. `league_table()` uses the sum of match durations as the denominator for every player in a competition. **Resumo global** already has the per-competition minutes and the competitions in which each player was called up, but `Database.leagues()` currently returns match counts and dates, not duration totals.

## Goals / Non-Goals

- **Goals:** Reuse the existing heat scale and give the global template the same denominator the competition table uses, including after duration corrections.
- **Non-goals:** Add a rank or heatmap field to the shared metrics results, persist display data, change the public API, or add client-side colour logic.

## Decisions

1. **Sum corrected durations from match facts.** Add a `possible_minutes` aggregate to the existing `Database.leagues()` query using the sum of `nominal + s1 + s2` for each `league` in the club. The global HTML route passes a per-competition mapping and its sum to the template. This avoids fetching every match or scanning participation rows again; it also counts each match only once. Using the top player's minutes as a ceiling would make green mean something different from the competition view.
2. **Reuse server-rendered heat styling.** Apply the existing `heat` filter and `.cell` style to the combined minutes and to competition cells where the player has call-up evidence (`p.leagues`). Keep the original integers and `data-v` sort values. Do not infer call-ups from positive minutes or calculate colours in JavaScript. Explain the scale and uncoloured zero in a visible legend, and give the two kinds of competition zero distinct text descriptions accessible to assistive technology.
3. **Keep the scales independent of the indicator selector.** Derive both denominators from the full league metadata, not from `scope_rows()`. `/api/clubs/{club_id}/summary` already passes selected fields from the league metadata to `global_summary()`; leave that payload unchanged.

## Risks / Trade-offs

- **Duration or scope drift** → Verify colour parity with the competition view and test unequal competition totals, a correction with stoppage time, and an indicator scope change. A player limited to one competition may be below green globally even after playing its full schedule; the legend should make clear that the combined scale uses all analysed matches.
- **Hue alone does not distinguish the two zero states** → Keep exact values and add meaningful text descriptions; check them in the rendered table as well as the visible colours.

## Migration Plan

No migration or backfill is required. Deploy or revert the query, route and template changes together.
