## Why

Competition views already show how much of the available playing time each player used, but the minutes in **Resumo global** are uncoloured. Reusing the same scale lets readers scan each competition and the club-wide total without losing the exact minutes.

## What Changes

- Colour each competition's minutes column in **Resumo global** against the available minutes in that competition, matching the corresponding competition view's total colour.
- Colour **Minutos (total)** against the duration of all analysed matches across the club. Both scales run from red at zero through amber at half to green at full available minutes.
- Keep a competition cell's `0` uncoloured when a player was never called up there. A player called up but never used has a red `0`. Keep the exact counts visible and explain the scale in a legend.
- Out of scope: changes to competition pages, rankings, sorting, indicator scope, minutes calculations, stored data, or JSON responses.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `stats-dashboard`: Add the competition and combined minutes colour scales to the global summary.

## Impact

Affects the global dashboard route and template, the competition metadata query supplying match-duration totals, and web regression tests. No new dependencies, migration, or API contract changes.
