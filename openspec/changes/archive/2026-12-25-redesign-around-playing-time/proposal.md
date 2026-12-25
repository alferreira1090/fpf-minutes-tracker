## Why

The dashboard's main job is to spot who is short of playing time, but it does not lead with that. The club overview shows two ratios and no players, per-competition figures hide that most players also play elsewhere, low minutes are painted red, and the intended typefaces are never loaded.

## What Changes

- **Overview leads with players.** The ten with the fewest minutes across all competitions come first, each with minutes and call-ups per competition, linking to the full list in the same order.
- **Fewest-first order** can be chosen on the competition and total pages.
- **Match timeline.** Each appearance is drawn as a bar showing when the player was on, on the competition table, the phone list and the match page. It replaces the red-amber-green fills and the substitute corner markers.
- **Total page** ("Resumo global" becomes "Total") drops the heat colours and the "multi" badge, and gets a player list on phones.
- **New look on every page of both sites:** light theme, Archivo served by the app, red and yellow in player figures reserved for cards, compact header and single-row navigation.
- **Match page** shows the players before the correction forms.
- **Smaller fixes:** dates as dd/mm/yyyy in the club list; indicators worded in plain language without "Indicador 1/2" or "Numerador/Denominador".

Out of scope: a dark-theme switch; thresholds, alerts or notifications for low playing time; new statistics beyond those above; the sign-in provider's pages and emails; layout changes to the upload, identity, matches and member-management pages (they take the new look only); any change to how minutes are calculated or stored.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `stats-dashboard`: overview content, competition view, phone lists, total page, match page order, ordering by fewest minutes, timeline display and visual rules.

## Impact

- Templates, styles and the small dashboard script under `web/`.
- Read queries for both the owner and member stores, and the pure aggregations, gain entry, exit, red-card and half-time values. JSON responses only gain fields.
- Font files and their licence are added to the packaged static assets.
- An additive database migration (two new read functions for the members' site; no table or data changes) and no new runtime dependency. Both hosted sites need redeploying.
