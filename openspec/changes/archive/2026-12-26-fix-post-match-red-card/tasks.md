## 1. Calculation

- [x] 1.1 Before editing, save each saved report's computed player rows and totals to a temporary file outside the repository, for the comparison in 2.1. Verify: the file lists all 37 matches.
- [x] 1.2 Add `Event.after_match` and set it in the parser for the "Depois do Jogo" block. Verify: a new case in `tests/test_parser.py` flags that block only, not another extra block.
- [x] 1.3 In the calculation, record post-match cards without time effect, skip their bounds check, store `post_match_card`, limit `extra_period_blocks` to other blocks, and count dismissal loss only when a player leaves the pitch. Verify: new cases in `tests/test_minutes.py` for the substitute with a post-match red, a duration correction on that match, and a red card after substitution; `python -m pytest tests/test_minutes.py tests/test_ingest.py`.

## 2. Verification on real reports

- [x] 2.1 Recompute all saved reports and compare with 1.1. Verify: only the Gondizalves match differs (number 18 has 26 minutes, 924/924); the temporary files are then deleted.

## 3. Match page

- [x] 3.1 Add the pt-PT warning title, show post-match cards as "depois do jogo" and offer only removal for them. Verify: a new case in `tests/test_web.py` covering the page text, the missing edit form and removal; then `python -m pytest`, including the PostgreSQL tests.

## 4. Release

- [x] 4.1 Deploy both sites to production and update the README's current state. Verify: both deployments are ready, signed-out requests are refused, and stored production figures are unchanged.
