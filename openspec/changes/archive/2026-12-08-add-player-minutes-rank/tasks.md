## 1. Ranked player tables

- [x] 1.1 Add an accessible, non-sortable `#` column immediately before **Jogador** in `league.html` and `global.html`. Render each row's 1-based position from the existing server order, with no change to the metrics, API or sorter. Verify with the rendered-table test in 2.1.
- [x] 1.2 Scope sticky positioning to the ranked tables in `app.css`. Give the rank column and player-name offset a shared width so the cells and headers stay aligned. Verify in 2.2 that both columns remain visible without overlap during horizontal scrolling.

## 2. Verification

- [x] 2.1 Add a regression test in `tests/test_web.py` using synthetic matches across two competitions. Assert the first two headers, consecutive ranks in each table, alphabetical ordering for equal minutes, and a multi-competition player whose global rank differs from their competition rank. Verify with `python -m pytest tests/test_web.py`, which also covers existing JSON parity and empty states.
- [x] 2.2 Open both ranked views in a browser using synthetic data with multi-digit ranks and a minutes order that differs from goals order. On initial load verify rank 1 has the most minutes; scroll horizontally to check rank and name alignment, then sort by **Golos** and verify that goals drive the row order without changing any player's rank.
