## Why

The owner needs to use FPF Minutos away from the machine that runs it today. A hosted deployment must keep player data private and preserve uploads and corrections after a restart or redeploy.

## What Changes

- Run the existing FastAPI/Jinja app on Vercel with owner-only Vercel Authentication on production and preview URLs. Keep the local workflow on localhost.
- Start production with empty durable storage for match data and original HTML. Keep preview storage separate; use only synthetic data there.
- Preserve the current multi-file import workflow and per-file outcomes within the hosting platform's request limits, including imports that need a later side selection or duration correction.
- Verify signed-out access is blocked before any real reports are uploaded. Serve fonts locally or use system fallbacks so hosted pages do not contact a font provider.
- Out of scope: importing existing local data, custom accounts or passwords, additional users or roles, public sharing, and changes to football calculations or existing JSON response formats.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `stats-dashboard`: Add a private single-owner hosted mode while retaining localhost defaults.
- `match-ingestion`: Preserve import limits and outcomes on the hosted platform, and make hosted facts and source reports durable across instances and deployments.

## Impact

Affects app startup, storage and ingestion boundaries, the upload page, deployment configuration and operational checks. Adds managed Postgres for hosted environments; existing local SQLite and uploads remain in place.
