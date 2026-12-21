## 1. Global summary heatmap

- [x] 1.1 Add possible minutes per competition to `Database.leagues()` and pass the per-competition and combined denominators to `global_page()`'s template context without changing the JSON summary. Verify the unequal-duration and duration-correction cases in 2.1.
- [x] 1.2 Render the existing heat scale on the global competition and total minutes cells. Use call-up evidence for the neutral `0`, add distinct accessible text for the two zero states and a pt-PT legend, and preserve the current values, sort keys and ranks. Verify the rendered states in 2.1 and the layout in 2.2.

## 2. Verification

- [x] 2.1 Extend `tests/test_web.py` with isolated synthetic matches in two competitions of unequal total duration. Check full, half and combined colour values, parity with the competition total colour, both zero states, a duration correction with stoppage time, and unchanged colours when the indicator scope changes. Check that the summary API gains no display fields. Run `python -m pytest tests/test_web.py`.
- [x] 2.2 Open **Resumo global** and a corresponding competition view in a browser with synthetic data. Compare competition colours, check that numbers and the legend are legible, and sort a minutes column to confirm that colours and ranks stay attached to each player.
