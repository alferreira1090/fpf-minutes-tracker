# Repository Guidelines

## Project Overview

FPF Minutos replaces a spreadsheet workflow: it turns saved FPF Centro de Resultados match reports into per-player minutes, call-ups, appearances, goals and yellow cards, with league and club-wide views. Input is saved HTML, not PDFs or live fetches.

## Architecture & Data Flow

`parse_fpf_html()` extracts both squads and the timeline from the report bytes. `IngestService` selects the club side by name or alias (asks if ambiguous), calls `compute_match()`, resolves club-scoped player identities, then writes match and participation facts. It retains the original HTML by SHA-256 for audit and duration corrections. Reuploads match by club and FPF match ID first, then by competition/date/home/away within the club. They preserve duration overrides and replace the match’s participation and identity audit rows in one SQLite transaction.

The web layer reads those facts and calls `metrics.py` for both Jinja pages and `/api` JSON. Totals are computed on read, not stored. JavaScript enhances sorting and uploads; there is no frontend build.

## Key Directories

- `src/fpf_tracker/domain/`: I/O-free parsing, match simulation, identity and aggregation. Keep FPF markup selectors in `parser.py` and football rules in `minutes.py`.
- `src/fpf_tracker/{services,storage,web}/`: ingestion and corrections, SQLite, and FastAPI with `web/templates/` and `web/static/`, respectively.
- `tests/`: synthetic unit and integration cases. `scripts/` contains the demo seeder, which uses the real ingest path.
- `openspec/`: feature workflow. The initial spec deltas are in `openspec/changes/add-fpf-match-ingestion-and-dashboard/specs/`.

## Development Commands

```sh
python -m venv .venv && source .venv/bin/activate
python -m pip install -e '.[dev]'
fpf-tracker                  # http://127.0.0.1:8000; API docs: /api/docs
python -m pytest             # full suite
```

- Wheel build when needed: `python -m pip wheel --no-deps --wheel-dir /tmp/fpf-wheels .`. No lint, formatter, or type-check command is configured.
- Synthetic UI smoke data: `python scripts/seed_demo.py data-demo && FPF_DATA_DIR=data-demo fpf-tracker`.
- New behavior: draft an OpenSpec proposal, spec deltas, design and tasks; run `openspec validate <change> --strict` before implementation. Name a verification command or test per task.

## Code Conventions & Common Patterns

- Use four-space indentation, `snake_case` and typed dataclasses for domain records. Write code/specs/docs in English and UI copy in European Portuguese (`pt-PT`).
- Keep services synchronous and inject dependencies through constructors and the app factory. `create_app(data_dir)` owns the database and service, also exposed on `app.state`. The async upload handler awaits the file read and then calls synchronous ingestion. Use `Database.connect()` for transactions and parameterized SQL.
- Use `MatchDataError` for unusable reports or impossible corrections, `Warn(code, message)` for recoverable discrepancies, and a per-file `Outcome` for upload results. Do not invent events to reconcile totals. Keep Jinja autoescaping; never execute or render raw uploaded HTML.
- Preserve one row per called-up player per match, even for unused substitutes. An appearance requires positive minutes. Pool indicator numerators and denominators rather than averaging rates; use `None` for zero denominators. Prefer FPF player IDs, audit name-only merges, and keep ambiguous names or conflicting IDs separate.

## Important Files

- `pyproject.toml`: dependencies, console script, packaged assets and pytest settings.
- `src/fpf_tracker/web/app.py`: `run()` and `create_app()`; HTML and JSON routes.
- `src/fpf_tracker/services/ingest.py`: import, side confirmation and duration correction. `src/fpf_tracker/storage/db.py`: schema, match lookup and read queries.
- `openspec/config.yaml`: product constraints and spec/task rules.

## Runtime/Tooling Preferences

Use Python 3.11+, a virtualenv, pip and setuptools. Node/Bun are not needed to run or test the app; npm is only used in the documented OpenSpec CLI setup. `FPF_DATA_DIR` defaults to `data` (`fpf.sqlite3` and `uploads/`); `FPF_HOST`/`FPF_PORT` default to `127.0.0.1`/`8000`. Only `data/` and `data-demo/` are covered by the data ignore rules. Never commit real reports or databases: they can contain minors’ names. Keep the unauthenticated server on localhost.

## Testing & QA

Use pytest; no coverage threshold is configured. Reuse `tests/fpf_fixture.py::build_page()` for synthetic HTML, and `scenario_basic()` for the hand-checked 93-minute, 1,023-player-minute case. Service tests use in-memory SQLite with temporary uploads; HTTP tests use `TestClient(create_app(tmp_path))` with an isolated real database. Never point tests at local user data.

Run the affected tests first, e.g. `python -m pytest tests/test_parser.py tests/test_minutes.py` or `python -m pytest tests/test_ingest.py tests/test_web.py -k correction`. For changes to match rules, check stoppage time, half-time substitutions, dismissals and homonyms as applicable. For output changes, check both rendered pages and the JSON API.
