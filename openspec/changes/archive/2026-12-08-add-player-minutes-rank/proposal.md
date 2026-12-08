## Why

The competition tables and Resumo global already list players by minutes played, but readers have to count rows to see a player's position. An explicit rank makes that position visible even when the table is sorted by another statistic.

## What Changes

- Add a `#` column immediately before **Jogador** in every competition player table and in **Resumo global**.
- Rank each table independently by total minutes played in its scope. On initial display, ranks run consecutively from `1` for the most minutes; equal minutes follow the existing alphabetical order, with a distinct rank for each row.
- Preserve the existing column sorting. Sorting by another column moves each player with their minutes rank; it does not recalculate ranks.
- Out of scope: changes to match audit tables, minutes calculations, indicators, JSON responses, or stored data.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `stats-dashboard`: Add visible, stable minutes ranks to the league view and global summary. This builds on the capability defined by the active `add-fpf-match-ingestion-and-dashboard` change; its baseline must be available before applying this spec delta.

## Impact

Affects the league and global summary templates and dashboard tests. No API, database schema, or dependency changes are expected.
