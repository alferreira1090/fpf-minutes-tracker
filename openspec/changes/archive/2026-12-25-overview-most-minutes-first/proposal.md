## Why

The club overview lists only the ten players with the fewest minutes, fewest first. The owner wants it to read the other way, like the other player pages.

## What Changes

- The overview lists every player across all competitions, most minutes first, with each competition's minutes and call-ups.
- It offers the same "Mais minutos / Menos minutos" choice as the competition and total pages, so the least played stay one tap away.
- The heading "Quem jogou menos" becomes "Minutos", and the link to the full list goes because the list is complete.

Out of scope: the order of any other page, rank numbers on the overview, and any change to indicators, competition cards or calculations.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `stats-dashboard`: which players the overview lists and in what order.

## Impact

The overview route, template and styles, and their tests. No database migration or dependency. Both hosted sites need redeploying.
