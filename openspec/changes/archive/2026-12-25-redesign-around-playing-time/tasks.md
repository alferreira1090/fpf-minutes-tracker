## 1. Data for the views

- [x] 1.1 Carry `minute_in`, `minute_out`, `red` and half-time through both stores' `metric_rows`, `match_infos` and `league_table` cells, and add per-competition call-ups and a least-played ordering to the aggregations, adding the members' functions as a new migration; verify with `python -m pytest tests/test_metrics.py tests/test_web.py` and the PostgreSQL member tests, including the cross-competition ordering and tie scenarios and that the old functions still answer

## 2. Visual system

- [x] 2.1 Add the Archivo files and licence, package them, and replace the colour and type tokens, header and navigation in the shared stylesheet and base template; verify the built wheel lists the font files and, in a browser, that they load from the app with no third-party request and that text and mark contrasts meet the spec

## 3. Pages

- [x] 3.1 Draw the match timeline in the competition table and phone list and add the order links; verify with `python -m pytest tests/test_web.py` and in a browser at 390, 1280 and 1440 pixels with a 30-match synthetic season: starter, substitute, unused and not-called-up cases, five players visible at 390 by 844, no sideways page scroll, sticky headings, latest-matches toggle and header sorting
- [x] 3.2 Rework the total page with proportions, dashes for not called up, no "multi" badge and a phone list, renamed "Total"; verify the global summary scenarios with `python -m pytest tests/test_web.py` and in a browser at 390 and 1440 pixels
- [x] 3.3 Lead the club overview with the ten least-played players and reword the indicators; verify ordering, fewer-than-ten and the full-list link with `python -m pytest tests/test_web.py` and in a browser
- [x] 3.4 Put players above the forms on the match page with the timeline, format club-list dates, check every remaining page in the new look and remove the unused `heat` filter and styles; verify with `python -m pytest` and screenshots of the match, matches, upload, identity, member-management and sign-in pages

## 4. Release

- [x] 4.1 Update README and run the full suite including the PostgreSQL tests; verify none are skipped
- [x] 4.2 Migrate the preview database and deploy both projects to preview with synthetic data; verify the overview, competition and total pages at phone width and that the fonts load on both sites
- [x] 4.3 Run the additive migration and deploy both projects to production; verify signed-out requests are still refused, the fonts load, and the user confirms the overview and a competition page on their phone
