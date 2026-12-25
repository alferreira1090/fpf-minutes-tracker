## Context

See proposal.md. Every table sits in `.table-wrap{overflow:auto;max-height:75vh}`. An `overflow:auto` box is also the reference for `position:sticky`, so headings can only stick to the page if the box does not clip. `league.html` is shared by the admin and members' apps; `app.js` sorts rows by the cell index of the clicked heading. There is no frontend build.

A throwaway restyle of the real page showed that 36 px match columns with vertical opponent names fit nine matches comfortably, and in the finished page 24 at 1440 px and 20 at 1280 px.

## Goals / Non-Goals

**Goals:**
- One vertical scrollbar, the page's.
- Readable without JavaScript.

**Non-Goals:**
- A second route, a phone-specific app or a new data shape. `dashboard.py`, `metrics.py` and the JSON stay as they are.

## Decisions

### Clip only on narrow screens
`.table-wrap` loses `max-height` everywhere. Above the existing 700 px breakpoint it uses `overflow:visible`, so headings stick to the page; a table wider than the screen then scrolls the page, not a box. At 700 px and below it keeps `overflow-x:auto` for the tables that remain tables there.

*Alternative:* keep a horizontal scroll box. It would stop the headings sticking.

### Summary columns first, with short headings
Order: `#`, Jogador, Min, %, G, A, J (matches with minutes), C (call-ups), then matches. Short headings carry their full label as title and accessible name, and the legend spells them out. J and C stay separate so both remain sortable.

### Fixed narrow match columns
36 px, opponent in vertical text clipped with an ellipsis at about 110 px, then day/month. The full opponent, date and duration stay in the heading's title, and the owner's heading still links to the match.

*Alternative:* numbering matches J1, J2. It loses the opponent, and app order is not the FPF matchday when there are cup or postponed games.

### Markers without extra width
The `↑` and `·` text markers would widen cells. "Came on" becomes a corner triangle; "unused" keeps the red 0 fill and gains a dashed outline. Both get screen-reader text.

### Hide old match columns in the browser
`app.js` hides match columns from the oldest end until the table fits, again on resize, and shows a button with the hidden count that toggles the whole season. Hidden cells stay in the DOM, so sorting by cell index is unaffected. Without JavaScript all matches show and the page scrolls sideways.

*Alternative:* a server parameter with a fixed count. The server does not know the screen width.

### Phone list rendered alongside the table
`league.html` renders a ranked list with one `<details>` per player from the same `t.players` and `t.matches`; CSS shows the list or the table by width. Opening a player needs no script. Match entries link to the match page on the admin app only, like the table headings.

*Alternatives:* restyle table rows as cards (the column order and hidden cells fight it); build the list in JavaScript (no content without it).

## Risks / Trade-offs

- [Markup is rendered twice] → about 33 players by 30 matches; small enough for one page. Both come from the same values, and a test compares them.
- [Vertical names are slower to read] → full name on hover; the phone list shows names horizontally.
- [Tests find league cells by position] → update them to the new order.
- [Cached `app.css` or `app.js` after deploy] → check the live pages load the new versions.

## Migration Plan

No data migration. Deploy admin and members to preview, check with synthetic data at desktop and phone widths, then deploy both to production. Rollback is redeploying the previous commit.
