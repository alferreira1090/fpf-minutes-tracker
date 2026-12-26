# FPF Minutos

Web app and JSON API that turn saved **FPF match-report pages** (Centro de Resultados, HTML) into per-player
**minutes, call-ups, appearances, goals and yellow cards**, per league and globally, plus two club utilization
indicators. It is the web version of the Excel tracker produced by the `fpf-player-match-tracker` skill and applies
the same rules (stoppage time, half-time substitutions, dismissals, per-match duration corrections, call-up evidence
for unused substitutes, pooled indicators).

> **Personal data warning.** Match pages and the database contain names of minors. Keep local data out of Git and
> deployment uploads. The local server binds to `127.0.0.1` without authentication; do not expose it to a network.
> Hosted access depends on Vercel Authentication protecting **all** deployment URLs.

## Run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
fpf-tracker                      # http://127.0.0.1:8000  (API docs: /api/docs)
```

1. Create a club (name as it appears on the FPF site, e.g. `Fc Famalicão`).
2. *Carregar jogos*: drop one or many saved FPF pages. Re-uploading the same match updates it (matched by FPF match id).
3. Open *Visão geral* (every player's minutes across all competitions), the league views, *Total*, *Jogos* (per-match
   audit, duration and event corrections) and *Identidades*.

A league view shows player totals first, then one column per match. When the season is wider than the screen, the most
recent matches are shown, with a button for the whole season. On a phone it is a ranked list of players; tap a player to
see each match. *Visão geral*, league views and *Total* can be ordered by most or fewest minutes. Each match is drawn as a bar from
kick-off to full time, filled over the time the player was on the pitch.

The pages use Archivo, served by the app from `web/static/fonts/` (SIL Open Font License, `OFL.txt` beside the files).

### Correcting a wrong report

Open the match from *Jogos* and go to **Correções**. The uploaded report is never changed; every correction is listed
next to what the report says and can be removed.

- **Corrigir um evento da ficha**: change a substitution, card or scorer, or cancel a substitution or card.
- **Acrescentar um evento**: add a substitution (the player coming on may be left unrecorded, which leaves the match
  unreconciled), a goal (only up to the published score; minute optional) or a card.
- Minutes are entered as the report writes them, with the half. A substitution at 40' or 45' of the first half counts
  as half-time, as for report events.

A correction that does not fit the match is rejected with the reason. Uploading the same match again keeps the
corrections. If the report's squads, events or score changed, they are **not applied** and the match shows *correções
por rever*: choose **Aplicar à ficha atual** or **Descartar todas**. Members see the resulting statistics only.

Environment: `FPF_DATA_DIR` (default `data`), `FPF_HOST` (default `127.0.0.1`), `FPF_PORT` (default `8000`).
Try it without real data: `python scripts/seed_demo.py data-demo && FPF_DATA_DIR=data-demo fpf-tracker`.

## Private Vercel runbook

### Before any deployment

1. With the owner, select or create the intended Vercel project **without deploying**. Keep automatic Git deployments
   disconnected until protection and both environments are configured. Get the owner's approval before creating any
   paid resource. If the project cannot protect production domains, do not deploy.
2. In **Settings → Deployment Protection**, enable **Vercel Authentication → All Deployments**. **Standard Protection
   leaves production domains public.** Use a project scope in which only the owner has access. Verify there are no
   other access grants, exception domains, share links, or automation bypasses. The admin surface does not
   authenticate users itself. Do not rely on obscurity, application origin checks, or an unpublished alias for
   access control. Members use a separate project (see [Members' site](#members-site)).
3. Provision separate private Postgres databases: empty production and synthetic-only preview. Do not copy local
   SQLite, reports, clubs, or identities. In each database, create a runtime role distinct from the migration role.
   Migrate each database from a trusted local shell with the `fpf-tracker-migrate` command (from the installed Python
   package). In that shell only, set `FPF_MIGRATION_DATABASE_URL` to the migration role's database URL and
   `FPF_DATABASE_RUNTIME_ROLE` to the pre-created runtime role's name. Migrations grant that role the app's data and
   sequence access, not schema ownership or DDL rights. Clear these variables after migration; never set the migration
   credential in Vercel. Verify the migration completed against the intended database before releasing.
4. Configure the following environment variables separately for **Production** and **Preview**. The first Vercel
   deployment can be production even without `--prod`, so production must already be protected, migrated and empty.

   | Variable | Value |
   | --- | --- |
   | `FPF_HOSTED_SURFACE` | `admin` for this project. Startup fails without it. |
   | `FPF_CLERK_ADMIN_SECRET` | Optional Clerk secret key of the same environment's instance. Enables **Gerir membros**. |
   | `FPF_DATABASE_URL` | The environment's **runtime** `postgresql://` URL, stored as a secret. Use the provider's pooled endpoint with TLS enabled. Preview and production must have different database credentials and storage. |
   | `FPF_ALLOWED_ORIGINS` | A comma-separated list of exact HTTPS origins for that environment's stable branch or custom domains. No wildcard, port, path, or trailing slash. Omit it if you only use the generated deployment URL. |
   | `VERCEL_URL` | Enable Vercel's system environment variables to supply the current deployment hostname automatically. This authorizes only that exact generated URL. Set `FPF_ALLOWED_ORIGINS` if system variables are disabled or you also use stable aliases. |

   A mutation needs an approved `Origin` matching the actual destination host; cross-origin writes, including between
   approved aliases, are denied. Use the approved alias or generated URL directly. Missing hosted configuration stops
   startup; `FPF_DATA_DIR` cannot select SQLite for the hosted entrypoint. The local `fpf-tracker` command is unchanged.
   Hosted API clients can use `/api/openapi.json`; hosted Swagger and Redoc pages are disabled to avoid third-party scripts.

### Release and verify with synthetic data only

1. Link the CLI to the verified project (or enable Git deployments) only after the pre-deployment checks. Use the FastAPI
   preset and repository root. The CLI upload allowlist ships the app and package metadata only; never commit reports,
   databases, credentials, or `.vercel/` link metadata. If the first deployment is classified as production, keep it
   empty and create a separate preview for synthetic testing. Do not promote a preview deployment to production.
2. As the owner, verify preview dashboard and JSON reads, multi-file upload with invented players, side confirmation,
   and setting and clearing a duration correction after a redeploy. Check that data responses have
   `Cache-Control: private, no-store` and that the app page makes no third-party font or script requests.
3. In a separate signed-out session and with an ungranted account, try the preview, production domain and generated
   aliases. Check HTML dashboards, JSON such as `/api/clubs`, and state-changing routes. For a test POST, include the
   target's `Origin` so the absence of authentication, not an origin error, is what blocks access. Expect a Vercel
   authentication gate and no data or writes; confirm the club list is unchanged afterwards. As the owner, verify
   production shows its empty state, with no synthetic preview records. Do not use real reports until these checks
   pass. If any URL fails the protection check, block access and fix protection before continuing.
4. Record the verified project scope, protection mode, checked URLs, and known-good protected production deployment
   without including secrets or report contents. To roll back, keep protection enabled and select the known-good
   **production** deployment with a compatible database schema. Do not restore or delete the database. If there is no
   compatible protected release, disable access until one is available. Recheck signed-out access after rollback.

The `fpf-minutes-tracker` Vercel project in `alflol-2806s-projects` uses **Vercel Authentication → All Deployments**,
with one workspace owner, no configured bypass, and the optional Vercel Toolbar disabled. Production and preview
use separate projects in the owner's Neon organization, connected through environment-scoped runtime credentials,
not through Marketplace. Both databases were migrated before release.

The owner verified [production](https://fpf-minutes-tracker.vercel.app) remained empty after two synthetic imports
in [preview](https://fpf-minutes-tracker-e6e0g32cv-alflol-2806s-projects.vercel.app). The preview correction persisted
across redeploy and could be cleared; the dashboard and JSON stayed private. Signed-out HTML, JSON, club creation
and correction requests redirected to Vercel sign-in on both environments and their generated URLs, including the
[team-scoped production alias](https://fpf-minutes-tracker-alflol-2806s-projects.vercel.app). The known-good
production rollback target is `dpl_GPueE85vGYaA1jTDbNh6Phm6za7T`
([deployment URL](https://fpf-minutes-tracker-agm2tgisw-alflol-2806s-projects.vercel.app)).

## Members' site

A second Vercel project (`fpf-minutes-members`) runs the same code read-only for invited people. It must not use
Vercel Authentication on its production domain: the app signs members in itself. It has its own database role, which
can read statistics for assigned clubs only and cannot read reports, audits or uploads, or change grants or facts.

1. In each database, create a second restricted login (no superuser, `CREATEDB`, `CREATEROLE` or role memberships)
   and migrate with `FPF_DATABASE_MEMBER_ROLE` set to its name, in addition to the two migration variables above.
2. Create separate Clerk instances for preview and production. In each, set sign-up mode to
   [Restricted](https://clerk.com/docs/guides/secure/restricting-access#invite-only) and add a confidential OAuth
   application with PKCE, scopes `openid email public_metadata`, and redirect URI `<member origin>/auth/callback`.
   A Clerk production instance needs a domain you own; its hosted sign-in pages do not work on `*.vercel.app`.
3. Configure the members project per environment:

   | Variable | Value |
   | --- | --- |
   | `FPF_HOSTED_SURFACE` | `member` |
   | `FPF_DATABASE_URL` | Pooled URL of the **member** role. Never reuse the admin runtime credential. |
   | `FPF_MEMBER_ORIGIN` | The one canonical `https://` origin. Other approved aliases redirect to it. |
   | `FPF_ALLOWED_ORIGINS` | Must include `FPF_MEMBER_ORIGIN`. |
   | `FPF_MEMBER_OIDC_ISSUER`, `FPF_MEMBER_OIDC_CLIENT_ID`, `FPF_MEMBER_OIDC_CLIENT_SECRET` | From the Clerk OAuth application. |
   | `FPF_MEMBER_SESSION_KEY` | At least 32 random characters. |

   Do not set `FPF_CLERK_ADMIN_SECRET` here; startup refuses it.

In the admin site, **Gerir membros** sends invitations (valid for 7 days), changes assigned clubs and revokes access.
Changes apply on the member's next request. Revocation is permanent: a revoked person cannot currently be invited
again, and neither can someone whose cancelled invitation had already created a Clerk account.

To roll back, pause the members project; if that is not possible, set the member database role to `NOLOGIN`. Keep the
schema and data.

Two setup points that are easy to miss:

- In Clerk, turn **off** Google (under SSO connections) so members set their own password, and set the development
  instance's **Paths → Fallback development host** to the member origin; otherwise sign-up ends on a Clerk page.
- A new Vercel project's first deployment is classified as production even with `--target=preview`.

### Current state

The Clerk app `fpf-minutos` (Vercel Marketplace, Hobby plan) is separate from the other apps in the workspace. Preview
uses its development instance, [the preview members' site](https://fpf-minutes-members-preview.vercel.app) and the
preview database. It is also behind Vercel Authentication. The preview was verified with synthetic `+clerk_test`
accounts, which send no email: invitation, password setup and reset, per-club isolation, live grant changes and
revocation, an uninvited account, admin correction visible to the member, owner-only routes returning 404, signed-out
requests stopped on canonical and generated URLs, and the production database password rejected by preview.

Production members' site: <https://minutos.ollie-agent.top>, using the Clerk production instance (Invite-only, no
social logins) and the restricted `fpf_viewer` role. The domain is set on the Clerk resource in Vercel (**Update
Configuration → Production domain**; the Clerk dashboard and API refuse the change). DNS on `ollie-agent.top` holds a
`minutos` CNAME to Vercel, Clerk's `clerk`, `accounts`, `clkmail` and two `_domainkey` CNAMEs, and `_dmarc.minutos`.
The `minutos` record is needed because the records below it stop the zone wildcard from covering it. The members
project uses Vercel Standard Protection: the canonical domain is public and the app signs members in,
`fpf-minutes-members.vercel.app` redirects there, and other generated URLs require Vercel sign-in.

Verified on production: signed-out and forged-cookie requests get no data, owner-only routes return 404, sign-up
without an invitation is refused, and the owner reaches **Gerir membros** through Vercel alone. The owner invited a
real address: the email was delivered (not to the Gmail inbox view at first), and after setting a password the member
saw only the assigned club. Production held one club then, so isolation between clubs was verified on preview only.

Match corrections (migration `004`, preview and production) run on admin deployment
`dpl_HSucz76y2ar4D6idsAg5uXoCdNYJ`. Its predecessor `dpl_2tbom8qGCs3WvMTzrL1vaNg1SeNi` works with the migrated
database but ignores corrections when it recalculates a match.

The playing-time design (migration `005`, preview and production) runs on admin deployment
`dpl_5FsTv2MREc22B8hZA8jLDpL4mRDQ` and members deployment `dpl_69PJqHvU8PT4mpiMcNytB4sG1BF3`. The migration only adds
members' read functions, so the previous deployments, `dpl_5VcV7923UZFpdDx1qnu1VLGsZAp5` (admin) and
`dpl_3y4AMaaqVbwjrtjm9Bk2Y6A6SWw5` (members), still work as rollback targets.

The overview that lists every player, most minutes first, runs on admin deployment `dpl_7Si5b5CBXwNJ8cLxD4ayUhHHVHgy`
and members deployment `dpl_FEnkmMToTVvxmLRrFCJ7DwiWVHTp`; the two playing-time design deployments above are its
rollback targets.

The post-match card fix (no migration) runs on admin deployment `dpl_BWj4JCD2hKkTUJqnLBY982wi9YxB` and members
deployment `dpl_4iw78yrYBUb7cpvfD79BUKRouR7f`; the two overview deployments above are its rollback targets. Stored
matches keep their figures until their report is uploaded again.

Rollback: pause `fpf-minutes-members`, or set `fpf_viewer` to `NOLOGIN`. The admin deployment with member management
is `dpl_DZGvQ68JJrYbZKaqFAzaE7sWTrse`; `dpl_GPueE85vGYaA1jTDbNh6Phm6za7T` predates it and remains compatible with the
migrated database.

## Test

```bash
pytest
```

Test pages are generated by `tests/fpf_fixture.py` with invented names, mirroring the FPF markup.
Hand-checked scenario: a 93-minute match whose players sum to 11 × 93 = 1023 minutes, including a name that appears
in both squads.

## How it is built (OpenSpec-driven)

Behaviour is specified first with [OpenSpec](https://github.com/Fission-AI/OpenSpec) (`npm i -g @fission-ai/openspec`):

```
openspec/
  specs/                 # current truth, one folder per capability (filled when a change is archived)
  changes/<name>/        # proposed changes: proposal.md, specs/ (deltas), design.md, tasks.md
  changes/archive/       # finished changes
```

Workflow for every new feature: `openspec new change <name>` → write proposal, spec deltas, design, tasks →
`openspec validate <name> --strict` → implement the tasks (with tests) → `openspec archive <name>`.
Claude Code skills for this workflow are in `.claude/skills/` (`/openspec-propose`, `/openspec-apply-change`, …).
The first change is `add-fpf-match-ingestion-and-dashboard`.

## Layout

```
src/fpf_tracker/
  domain/     pure logic: parser.py, minutes.py, identity.py, metrics.py   (no I/O, heavily tested)
  storage/    SQLite and Postgres storage and migrations
  services/   ingest orchestration (parse -> compute -> identity -> store)
  web/        FastAPI app, pt-PT templates, static assets
tests/        unit, service and web tests
scripts/      seed_demo.py (synthetic demo data)
```

## Known limits (v0.1)

- No Excel export. Identity merges cannot be edited by hand yet.
- Corrections cannot edit squads or choose between two same-named players in one squad.
- The FPF player id taken from the lineup photo URL is assumed stable across matches; the *Identidades* page lists every
  merge made by name only, and every homonym, so this can be checked against real data.
