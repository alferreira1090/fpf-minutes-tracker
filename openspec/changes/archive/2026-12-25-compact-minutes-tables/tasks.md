## 1. Scrolling

- [x] 1.1 Remove the fixed table height and clip only at 700 px and below; verify in a browser at 1440×800 that the competition, global and match pages have no inner scrollbar and headings stay visible at the last row.

## 2. Competition table

- [x] 2.1 Reorder to totals first with short headings, narrow match columns, vertical opponent names and the new markers and legend; update the position-based assertions and add one for the column order and the unused-substitute marker; `pytest tests/test_web.py tests/test_member_web.py` passes.
- [x] 2.2 Hide the oldest matches that do not fit, with the whole-season control; verify with a synthetic 30-match competition at 1440 and 1280 px: newest matches shown, hidden count correct, toggle both ways, totals unchanged, sorting still works, resizing re-fits.

## 3. Phone list

- [x] 3.1 Render the ranked player list with per-player matches; test that its players, order and minutes equal the table's and that not called up, unused and came on differ; `pytest tests/test_web.py tests/test_member_web.py` passes.
- [x] 3.2 Verify at 390×844 that the list replaces the table, the page does not scroll sideways, a player opens by tap, and the global summary still scrolls sideways without an inner vertical scroll.

## 4. Release

- [x] 4.1 Run `pytest`; all pass.
- [x] 4.2 Deploy admin and members to preview and check a competition page with synthetic data at desktop and phone widths, with the new styles and script loaded.
- [x] 4.3 Deploy both to production; verify signed-out requests are still refused and the admin competition page shows the new layout; the owner confirms the members' list on their phone.
