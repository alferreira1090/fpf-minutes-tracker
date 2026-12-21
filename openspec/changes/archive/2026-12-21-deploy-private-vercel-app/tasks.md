## 1. Durable storage

- [x] 1.1 Extract repository and source-store operations from `IngestService` and inject them through the app factory. Keep the existing SQLite database and on-disk reports readable without migration. Verify with `python -m pytest tests/test_ingest.py tests/test_web.py` in local mode, using only temporary data.
- [x] 1.2 Add the Postgres schema migrations, runtime repository, private report store, and club-scoped pending side selections. Serialize match writes per club and keep the replacement atomic. Verify against a disposable Postgres database: fresh schema, restart between side confirmation requests, apply and clear a correction from a new app instance, and overlap re-uploads while preserving a prior correction and one set of match facts.

## 2. Hosted app and uploads

- [x] 2.1 Export the ASGI app for Vercel with explicit hosted configuration, approved origins for writes, private/no-store data responses, and no third-party font imports. Exclude local data, secrets and Vercel link metadata from deploy artifacts. Verify missing config cannot select SQLite, cross-origin writes leave no changes, and authorized same-origin pages and writes still work with synthetic data.
- [x] 2.2 Implement bounded Postgres upload staging and the hosted browser submission flow, keeping the local multipart path. Verify one 5 MiB report and a batch over 4.5 MB import successfully, a file just over 5 MiB fails without blocking valid files, the 50-file selection limit is enforced, and interrupted or retried uploads leave no partial or duplicate matches. Verify that staging expiry does not remove original reports and that the browser shows pt-PT outcomes and the side-confirmation action.

## 3. Protected deployment

- [x] 3.1 With the owner, select or create the intended Vercel project, enable and verify **Vercel Authentication → All Deployments** before any deploy, and configure separate empty production and synthetic-only preview databases. Verify scope, no extra grants or bypass settings, separate runtime credentials and successful migration in each environment; get approval before creating any paid resources.
- [x] 3.2 Deploy and verify with synthetic data only in the protected preview. Check signed-in upload, JSON, side confirmation and correction after a redeploy; check signed-out or ungranted access on the preview, production domain and generated aliases for HTML, JSON and state-changing routes. Verify production starts empty and preview data is absent before any real upload. Record the protection settings and rollback steps without recording credentials or report contents.
