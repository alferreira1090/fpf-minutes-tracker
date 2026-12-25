## 1. Calculation

- [x] 1.1 Warn about goals by players off the pitch. Verify bench scorer, unused substitute and same-minute boundaries with synthetic pages: `python -m pytest tests/test_minutes.py`.
- [x] 1.2 Apply corrections to a parsed match and handle corrected events: add, change and remove for substitutions, goals and cards, unrecorded substitute, half-time rule, every rejection in the spec, and two scrambled substitutions fixed one at a time. Verify: new `tests/test_corrections.py` with `python -m pytest tests/test_corrections.py tests/test_minutes.py`.

## 2. Storage and persistence

- [x] 2.1 Store corrections per match in SQLite and PostgreSQL (migration `004`), including an existing SQLite database gaining the table on start. Verify: `python -m pytest tests/test_ingest.py`, and the storage tests against a disposable PostgreSQL with `FPF_TEST_POSTGRES_URL` set.
- [x] 2.2 Route import, side confirmation, duration correction and correction add, remove, apply and discard through one recalculation, holding corrections when the content fingerprint changes and saying so in the upload outcome. Verify same content with different bytes, changed events, apply and failed apply, duration correction with corrections, and rollback on rejection: `python -m pytest tests/test_ingest.py -k correction`.

## 3. Owner interface

- [x] 3.1 Add the events list, correction forms, corrections beside the report's version, held-correction actions and the match-list marker, in pt-PT. Verify pages and actions over HTTP, escaping of names, and that the member application returns 404: `python -m pytest tests/test_web.py tests/test_member_web.py tests/test_hosted.py`.
- [x] 3.2 Try the pages in a browser on demo data (`python scripts/seed_demo.py <tmp dir>`). Verify with screenshots that a substitution, a goal and a card can be corrected and removed, and that a rejection shows its reason.
- [x] 3.3 Describe corrections and re-upload review in the README. Verify the steps against the running demo.

## 4. Release

- [x] 4.1 Migrate the preview database and deploy the admin preview. Verify with synthetic data that a correction changes the statistics, survives re-upload and is refused to a member.
- [x] 4.2 Migrate production and deploy the admin project. Verify the deployment is ready, a signed-out request still requires Vercel sign-in and stored statistics are unchanged. Entering real corrections stays with the owner.
