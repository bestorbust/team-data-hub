# DataHub

A multi-tenant workplace data integration platform.

[Open DataHub](https://team-data-hub.vercel.app/). Sign in with an invited Google
account. Your administrator assigns your organisation, teams and role.

## Overview

DataHub collects, processes and presents authorised
information from Jira, GitHub, Google Calendar, Slack and Microsoft Teams.

## How it works

```mermaid
flowchart LR
    Web[React workspace] -->|Sign-in and API requests| API[FastAPI]
    API -->|Verify credential| Google[Google Identity]
    API -->|Sessions, permissions, jobs and activity| DB[(PostgreSQL)]
    Worker[Sync worker] -->|Claim jobs and replace snapshots| DB
    Worker -->|Read| Providers[GitHub, Jira and Calendar]
```

Admins invite users, connect providers, assign resources and map external identities.
Managers see all activity for resources assigned to their teams. Members see their
own GitHub contributions, assigned Jira issues, Calendar events they organise
or attend, and mapped Slack or Teams messages. A member needs both a team resource assignment and a matching identity
for the integration. The API applies these rules before building filters and totals.

A provider site can be connected independently to more than one organisation.
Each connection has separate credentials, snapshots, identity mappings and team
resource assignments. Reusing a Jira site does not reuse another organisation's
permissions. Only an administrator can create those connections.

PostgreSQL enforces relationships between organisations, teams, users and provider
connections. Composite foreign keys prevent cross-organisation assignments.
The worker stores raw payloads and processed records separately. Routine syncs use
provider update cursors where available, merge changed records, and reconcile a
full snapshot at least every 24 hours. Failed refreshes keep the previous processed
view available. Historical snapshots are not retained.

The [workspace queries](backend/app/api/workspace.py) join records to integrations
and organisations, then group visible records by activity type. Existing indexes cover
integration, resource and kind, team resource lookup, user identities and queued
jobs. For larger datasets, measure the filtered activity queries before adding
an index on integration and event time.

## Team Insights

Choose one team to review overdue Jira work, long-open GitHub pull requests and
the next seven days of meetings. The page shows when each visible source last
synced. Run a full sync after updating so older issues have a status category.

Use the Jira key in a commit message, pull request title, source branch or
meeting title. For example, a change on `fix/BACK1-5-login` can appear next to
issue `BACK1-5`. Both records must be visible to the viewer in the selected team.
Repeated or ambiguous keys never create duplicate links. The rules run on the
stored snapshot without a paid AI service.

- An overdue issue has a deadline before today in UTC and a known incomplete
  status category. Unclassified issues are flagged separately.
- A non-draft pull request open for at least seven days is highlighted.
  The review label requires a reviewer or team request in the GitHub snapshot.
- Each section shows up to 12 results and up to five related records per result.
  A missing provider can indicate no assigned resource, no matching identity or
  an empty snapshot. Admins can check **Access** for observed provider IDs and
  mappings that have no matching activity.

The **Unified agenda** combines visible upcoming calendar events and Jira issue
deadlines. The **Workplace assistant** answers common questions and searches
authorized activity using deterministic rules; it does not send workplace text
to an external AI service. Use **Export filtered CSV** for authorized records and
**Admin → Audit history** to review administrative edits.

GitHub and Jira webhook signatures are verified with a per-integration secret.
Callbacks queue a provider refresh and discard the callback body. See
[operations](docs/operations.md)
for Slack and Microsoft Teams setup requirements.

## Local development

Use Python 3.12, Node.js 22 or later and an empty PostgreSQL database.
These PowerShell commands start in the repository root.

1. In `backend`, copy `.env.example` to `.env` if you have no local configuration.
   Set `DATABASE_URL` and `DIRECT_DATABASE_URL` to PostgreSQL URLs. For local
   development they can point to the same database. Migrations and advisory
   locks need a direct connection. Set `APP_ENV=development` for local HTTP only.
2. Set `INITIAL_ADMIN_EMAIL` to your Gmail or Google Workspace address and
   `GOOGLE_CLIENT_ID` to a Google web client configured for `http://localhost:5173`.
   Use a stable Fernet key for `INTEGRATION_ENCRYPTION_KEY` in both the API and worker.
   Keep keys and tokens out of tracked files.
3. Install dependencies, apply migrations, seed the administrator and start the API.

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

4. In another terminal, run `npm ci` and `npm run dev` from `frontend`.
   Open [DataHub](http://localhost:5173) and sign in as the seeded administrator.
   The seed creates roles and the initial administrator only.
5. In a third terminal, run the worker from `backend`.

```powershell
.\.venv\Scripts\python.exe -m scripts.sync_worker --watch --auto
```

Create an organisation and team under **Users & Teams**. Connect a GitHub
organisation or Jira site with read access under **Integrations**. For Calendar,
set `CALENDAR_SERVICE_ACCOUNT_EMAIL`, configure Google application credentials
that can impersonate that account and share a secondary calendar with it.
Use **Sync** to queue a refresh, then **Access** to assign resources and identities.
The worker checks for due integrations every minute with a default interval of
30 minutes. Use **Refresh** in the workspace to see new results.

## Checks and deployment status

The [verification report](docs/evaluation.md) lists test cases, observed results
and outstanding work.
The [user linking guide](docs/user-linking.md) explains invitations, personal
views and the editing controls in Administration and Access. The [database
diagram](docs/database-diagram.md), [technology decision log](docs/technology-decisions.md),
and [five-minute demo script](docs/demo-script.md) cover review materials. See
[security limitations](docs/security-limitations.md) and the
[Part C reflection draft](docs/ai-usage-reflection-draft.md) before submission.

Run `python -m pytest -q` in the activated backend environment. Tests use
in-memory SQLite and simulated Google sign-in by default. To exercise PostgreSQL,
point `DATAHUB_TEST_DATABASE_URL` at a separate, empty, migrated local database
named `datahub_test` using the `postgresql+psycopg` driver. Run `npm run lint`
and `npm run build` from `frontend`. For a local read-only concurrency trial,
use `backend/scripts/load_test.py` with 150 VUs. Set
`DATAHUB_TEST_SESSION_COOKIES` to semicolon-separated test-user session tokens
in the current shell. The script targets localhost only and reports latency
and HTTP errors. It has not been run for this change.

GitHub Actions runs tests, dependency audits, lint and the frontend build on
pushes and pull requests. The Dockerfile packages the frontend and API together.
The worker runs separately using the same image. AWS releases run after
successful CI checks on main. The [Cloud Run guide](docs/operations.md)
documents the optional GCP deployment path.

## AWS and Vercel

Deploy `frontend` as a Vite project on Vercel. Its `vercel.json` forwards `/api`
to the Lambda backend, keeping sign-in and session cookies on the same domain.
Add the production Vercel URL to the Google OAuth client's allowed JavaScript
origins. API responses are excluded from browser and CDN caching.

`Dockerfile.lambda` builds one backend image for two functions. The API uses
256 MB and a 30-second timeout. The worker uses 512 MB and a five-minute timeout.
EventBridge checks the sync queue every five minutes, and provider refreshes
become due every 30 minutes. Each worker invocation processes at most eight jobs.
Long jobs use the existing locks and recovery mechanism.

Neon remains the database. Runtime settings come from the existing backend
configuration and are encrypted in Lambda. Calendar uses temporary AWS
credentials and Google Workload Identity Federation. No Google private key is
required. Deployment does not change the database schema.

`infrastructure/aws_lambda.py` handles initial setup, image publishing, functions,
the schedule and budget alerts. GitHub Actions can publish images and update
the two functions after tests pass on main. Its role is restricted to this
repository, branch and deployment resources. Vercel deploys frontend pushes
through its Git integration.

This setup targets assessment traffic below INR100 per month using AWS's free
allowances and the account's available credits. There is no fixed-price guarantee.
Logs expire after three days, and the registry keeps two images. A US$0.75 monthly
budget sends alerts at 50%, 80% and 100%; it does not stop spending. Check credits
and usage in AWS Billing before extending the deployment. The current account
allows 10 concurrent Lambda executions and does not allow smaller per-function
reservations. To pause usage, disable the schedule and set both functions'
reserved concurrency to zero. Image storage remains until its repository is removed.

Application and database checks are available at `/api/health` and
`/api/health/db`. Worker logs are in `/aws/lambda/datahub-sync`, and API logs are
in `/aws/lambda/datahub-api`. Check the application's sync history for provider
failures. The first cloud worker run completed five GitHub, Jira and Calendar
syncs with no failures. Three initial database-health requests took 1.6–2.2
seconds from the developer's machine, including network latency. A separate
load test is needed to measure capacity for 3,000 users.
