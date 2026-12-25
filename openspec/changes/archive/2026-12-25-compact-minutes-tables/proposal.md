## Why

The per-competition minutes table does not fit the screen. It sits in a fixed-height box that scrolls both ways, its totals are off to the right of every match, and on a phone less than one match is visible. Members read it on phones, and the table grows with every match.

Measured with nine matches and 33 players: at 1440×800 the table is 2021×1478 px inside a 1374×598 px box; at 390 px wide the frozen rank and name columns take 266 of the table's 356 px.

## What Changes

- Tables scroll with the page. No table is confined to a fixed-height box, and on wide screens the column headings stay in view.
- Competition table: player totals move before the match columns.
- Competition table: match columns become narrow, with the opponent written vertically above the date. Substitute markers become a corner mark (came on) and a dashed outline (unused).
- Competition table: when the season does not fit the screen, the latest matches that fit are shown, with a control to show the whole season.
- Phones: the competition view becomes a ranked list of players. Opening a player shows their matches and totals.

Out of scope:

- A phone layout for **Resumo global** or for owner-only pages; they keep their tables and only lose the fixed height.
- Sorting the phone list; it stays in minutes rank order.
- Any change to figures, calculations, JSON, stored data or who can see what.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `stats-dashboard`: the league view gains a column order, a fit-to-screen rule and a phone layout; tables across the dashboard scroll with the page.

## Impact

- `web/templates/league.html`, `web/static/app.css`, `web/static/app.js`. The global summary and match pages change only through the shared table styles.
- `tests/test_web.py`: assertions that read league table cells by position.
- Deployment: both the admin and the members' projects, since they share templates and styles. No database migration.
