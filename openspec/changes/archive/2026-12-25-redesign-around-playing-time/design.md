## Context

Server-rendered pages with one stylesheet and one small script, shared by the owner and members' sites. `participations` already stores `minute_in`, `minute_out` (elapsed match clock) and `red`, but neither store's `metric_rows` returns them. The members' store reads through PostgreSQL functions with a fixed column list, so it needs a schema migration. In the club's real data, 30 of 33 players with Sub-15 matches also appear in another competition, so "least played" must be measured across competitions.

## Goals / Non-Goals

**Goals:** one visual system for all pages; playing time readable at a glance on a phone; no new dependency or build step.

**Non-Goals:** see the proposal's out-of-scope list.

## Decisions

### Least played is total minutes across competitions
Chosen by the user. Shares of possible minutes were rejected as the overview measure: per competition they flag players who play in another age group, and measured only over call-ups they hide players who are rarely called up. A player who joined late therefore ranks low; the call-up counts beside the figure show why. No threshold is invented: the overview lists the ten lowest.

### Order is a query parameter
`?order=fewest` on the competition and total pages, offered as two links. The server orders rows and the phone list, keeping the rank computed most-first, so it needs no script and the overview can link to it. Table header sorting stays as it is. Ties are broken by name in both directions.

### Timeline is plain HTML and CSS
A track with one absolutely positioned fill: left `minute_in / T`, width `minutes / T`. Each appearance is a single stretch (`minute_out - minute_in == minutes`). Half-time sits at `(nominal // 2 + s1) / T`, so `MatchInfo` carries it. No SVG, canvas or script. The `heat` filter and its styles are removed once unused.

### Members' functions get new names
`005_member_timeline.sql` adds `metric_rows_v2` and `match_infos_v2` and leaves the originals. Replacing them in place was rejected: the deployed members' code builds its records from every returned column, so extra columns would break it until the new deployment was live, and would block rollback. The migration revokes public execution and `migrate.py` grants the member role both sets.

### Tokens
`--chalk #fff`, `--ink #14201b`, `--quiet #57655e`, `--pitch #1f7a4d`, `--line #e3e9e5`, `--yellow #e8b400`, `--red #c8102e`. Green is playing time and links; buttons are ink. Card marks get an ink outline because yellow on white is below 3:1. An unused substitute's empty bar gets a `--quiet` outline. Error and warning messages about an upload or correction are not player figures and keep red and amber.

### Type: Archivo, self-hosted
One variable family with width and weight axes: narrow for figures, wide for page titles, tabular figures in columns. Latin and Latin-Extended WOFF2 subsets plus the OFL licence go in `web/static/fonts/`, added to `package-data`. Rejected: a font service (hosted pages may not fetch third-party fonts) and system fonts (they differ per device, which is today's problem).

### Page layout
Header holds brand, club name and the sign-out or member-management control; the privacy notice moves to the footer and the tagline goes. Club navigation is one row, scrollable within itself on phones. "Resumo global" is renamed "Total". The approved phone mock-up is the reference:

```text
Sub-15                                  Visão geral
FC Famalicão, 9 jogos, 773 min          Quem jogou menos
[Sub-15] Sub-16  Taça AF  Total         1  Nome     0'
Mais minutos | Menos minutos                 Sub-15 0' (1 conv.)
1  Nome                        773'          Sub-16 0' (2 conv.)
[████][████][███ ][████][ ███]          ... ten rows, then "Ver todos"
9 de 9 jogos           100% do tempo    indicators, competitions
```

## Risks / Trade-offs

- [With 30 matches a strip segment is about 9 px] → it still shows who plays regularly; the expanded list shows exact times.
- [Laptop table, match page and overview were not mocked up] → check them in a browser and on preview before release.
- [Two read implementations can drift] → the PostgreSQL member tests compare both.
- [Light theme is an assumption about reading at the pitch] → the user approved the mock-up; colours stay in variables.

## Migration Plan

For preview, then production: run the migration (additive, with the member role set), then deploy both projects and check them, including font loading. Roll back by promoting each project's previous deployment; the added functions can stay.
