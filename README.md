# DataHub

DataHub brings GitHub, Jira and Google Calendar activity into one workspace. We collect provider data, save the raw payloads, process them into common records and show each user the information they are allowed to see.

[Live application](https://team-data-hub.vercel.app/) · [GitHub repository](https://github.com/bestorbust/team-data-hub)

## Sign in and assessor access

DataHub uses Google Sign-In. There is no separate DataHub password or public signup.

1. Share the Google email addresses you want to use with the project privately.
2. I can create the accounts and assign their access **before the first sign-in**.
3. Open the live application, select the invited Google account and check the role shown.
4. Use separate accounts or browser profiles to compare Admin, Manager and Member views.

| Role | Access |
| --- | --- |
| Admin | Manages organisations, teams, users, connections, resources and identities. Sees collected activity across active integrations and audit history. |
| Manager | Sees collected activity for resources assigned to their teams. Cannot administer the platform. |
| Member | Sees personal matching activity within assigned team resources. Cannot administer the platform. |

A Manager does not need a personal provider identity mapping. A Member needs both an assigned team resource and a confirmed provider identity. A person can have different roles in different teams.

## Features

- GitHub repositories, branches, commits and pull requests; Jira projects, boards and issues; shared Google calendars and events.
- Separate raw and processed storage in one PostgreSQL database.
- Overview and provider views, filters, activity details, status breakdowns and activity over time.
- Backend access checks before returning records, totals, insights or exports.
- Scheduled collection and processing, manually queued refreshes and sync history.
- Selected administrative changes recorded in audit history.

The dashboard reads stored snapshots. It does not contact every provider whenever a user opens a page. Permissions, collection windows and API limits mean this is not a complete archive of all provider history.

## Architecture

```mermaid
flowchart LR
    Browser[React and TypeScript] --> Vercel[Vercel static frontend]
    Vercel -->|/api rewrite| API[FastAPI on AWS Lambda]
    API -->|Verify sign-in| Google[Google Identity]
    API --> DB[(Neon PostgreSQL)]
    Schedule[EventBridge every 5 minutes] --> Worker[Worker Lambda]
    Worker --> Providers[GitHub / Jira / Calendar]
    Worker -->|Raw and processed data| DB
    CI[GitHub Actions tests and scans] --> ECR[ECR image]
    ECR --> API
    ECR --> Worker
```

React handles the screens. FastAPI handles authentication, administration and queries. The worker handles collection and processing. Neon is the managed database; Lambda is managed compute, so we do not maintain a virtual machine. Frontend and backend release separately. The `/api` rewrite keeps browser requests and session cookies on the frontend's origin.

```text
backend/
  app/api/           Routes and request validation
  app/auth/          Google verification and session helpers
  app/integrations/  Provider clients, collector, processor and credentials
  app/models/        Database tables and relationships
  app/services/      Permissions, workspace, insights, assistant and audit
  app/workers/       Scheduler, job queue, locks and recovery
  app/entrypoints/   Lambda API and worker handlers
  migrations/       Alembic schema migrations
  scripts/          Seed, local worker and local load tests
  tests/            Backend regression tests
frontend/src/
  api/              Backend request functions
  types/            TypeScript data shapes
  pages/            Main screens
  components/       Reusable UI
  styles/           Layout and page styles
infrastructure/     AWS release/setup and optional GCP alternative
.github/workflows/  Tests, scans and backend release pipeline
```

## How the project works

### Login

The frontend sends Google's signed identity credential to the backend. The backend verifies it against DataHub's Google client ID and checks the invited, active account. It then creates a separate DataHub session, stores only the session token's hash and sets an HTTP-only cookie. Later requests check expiry, account status and permissions. Google proves identity; DataHub decides access. Unknown emails cannot sign themselves up.

Code: [auth API](backend/app/api/auth.py), [security helpers](backend/app/auth/security.py), [Login page](frontend/src/pages/Login.tsx).

### Connect a provider

An Admin selects an organisation, provider and connection details. The backend validates the fields, selects the provider class, checks access, encrypts any stored token and saves the connection. The separate Test action repeats the access check. Neither action collects the full activity snapshot.

| Provider | Required setup |
| --- | --- |
| GitHub | Organisation name and token with access to intended repositories |
| Jira | Atlassian site URL, email, Cloud ID and API token with project/board access |
| Calendar | Shared secondary Calendar ID; share it with the configured service account |

Calendar uses service-account impersonation. AWS-to-Google workload identity supports temporary credentials without a stored Google private key. This is separate from a user's Google login. A successful provider check can still report no visible resources.

Code: [integration API](backend/app/api/integrations.py), [registry](backend/app/integrations/registry.py), [provider clients](backend/app/integrations).

### Collect, store and process

The collector fetches API pages. Ingestion saves the original payloads in `raw_provider_data`. The processor extracts common fields into `provider_records`, with extra provider details stored as JSON.

| Record | Title / actor / date |
| --- | --- |
| GitHub commit | Message / GitHub author login / author timestamp |
| Jira issue | Summary / assignee account ID / creation time |
| Calendar event | Summary / organiser email / event start |

Processing also combines branches for duplicate GitHub commits and attaches Jira board relationships. Calendar attendance helps determine Member access, but attendee lists are not returned in workspace responses.

The cloud worker wakes every **five minutes**. It normally queues integrations with no recently queued job within **30 minutes**, provided none is queued/running. The local automatic worker checks scheduling every minute. Manual refreshes and authenticated GitHub/Jira webhooks can queue work sooner.

Routine refreshes use incremental changes where supported; a full reconciliation becomes due at least every 24 hours. Collection and processing use separate transactions. Failed collection rolls back a partial raw replacement. Failed processing rolls back the processed replacement, preserving the previous view. New raw data can be processed again without another fetch.

One active queued/running job is allowed per integration. Workers claim jobs with row locks and use a PostgreSQL advisory lock to avoid overlapping syncs. Recovery marks abandoned running jobs failed after 60 minutes when their lock is no longer held; it does not automatically replay every failure.

Code: [collector](backend/app/integrations/collector.py), [processor](backend/app/integrations/processor.py), [ingestion](backend/app/services/ingestion.py), [job queue](backend/app/workers/job_queue.py).

### Assign access and show data

After a successful sync, the Admin assigns resources to a team. For Members, the Admin also confirms and maps the actual provider identity. Observed identity suggestions are not automatically trusted or linked.

The query first finds assigned team resources. Managers can see activity there; Members additionally need an identity match. Organisation and integration IDs remain part of these checks. Only then do filters, totals and pagination apply. Changing a team ID or hiding a menu is not the security boundary: the backend enforces permissions.

Code: [permissions](backend/app/services/access.py), [workspace API](backend/app/api/workspace.py), [Workspace page](frontend/src/pages/Workspace.tsx).

## Add-ons

| Feature | How it helps |
| --- | --- |
| Cross-provider links | Exact Jira keys connect authorised GitHub changes, PR source branches and meetings to issues. Ambiguous keys are not linked. |
| Team Insights | Highlights overdue issues with known incomplete status and non-draft PRs open at least seven days. |
| Unified agenda | Combines upcoming meetings and near-term Jira deadlines in date order. Matching records are not required. |
| Workplace assistant | Uses keyword rules or searches authorised titles/Jira keys. It is not an LLM. Find it in Team Insights → Ask your workspace. |
| CSV export | Shares filtered authorised records and neutralises spreadsheet formulas; maximum 20,000 records per export. |
| Access Review | Helps identify missing resource/identity mappings. The current review endpoint loads the review set; large directories need further optimisation. |
| Audit history | Records selected Admin actions, who performed them and when; not every login or request. |

Main files: [insights.py](backend/app/services/insights.py), [assistant.py](backend/app/services/assistant.py), [workspace_export.py](backend/app/services/workspace_export.py), [audit.py](backend/app/services/audit.py), [webhooks.py](backend/app/services/webhooks.py).

## Database design

PostgreSQL suits the related users, organisations, teams, connections and permissions. Foreign keys prevent invalid relationships, and transactions keep changes consistent. SQLAlchemy defines models and Alembic versions schema changes.

```mermaid
erDiagram
    USERS ||--o{ ORGANISATION_MEMBERSHIPS : joins
    ORGANISATIONS ||--o{ ORGANISATION_MEMBERSHIPS : contains
    ORGANISATIONS ||--o{ TEAMS : owns
    ORGANISATION_MEMBERSHIPS ||--o{ TEAM_MEMBERSHIPS : permits
    TEAMS ||--o{ TEAM_MEMBERSHIPS : contains
    ROLES ||--o{ TEAM_MEMBERSHIPS : defines
    ORGANISATIONS ||--o{ INTEGRATIONS : owns
    TEAMS ||--o{ TEAM_RESOURCE_ACCESS : assigns
    INTEGRATIONS ||--o{ TEAM_RESOURCE_ACCESS : supplies
    USERS ||--o{ EXTERNAL_IDENTITIES : maps
    INTEGRATIONS ||--o{ EXTERNAL_IDENTITIES : scopes
    INTEGRATIONS ||--o{ RAW_PROVIDER_DATA : stores
    INTEGRATIONS ||--o{ PROVIDER_RECORDS : processes
    INTEGRATIONS ||--o{ SYNC_RUNS : tracks
    USERS ||--o{ AUTH_SESSIONS : authenticates
    USERS ||--o{ AUDIT_LOGS : acts
```

Admin is a platform role on User. Manager/Member are team roles. Composite foreign keys keep resource and identity mappings within their organisation. Raw/processed records have unique integration/type/resource/external-ID keys.

Indexes cover record integration/resource/type, identity user/integration, team-resource lookup, sync status and audit organisation/time. For larger histories, measure query plans before adding an integration/event-time index. Extra indexes also increase write cost.

Example join and aggregate: stored activity totals by organisation/provider. This is an Admin reporting example, not the Member permission query.

```sql
SELECT o.id, o.name, i.provider, COUNT(*) AS activity_count
FROM provider_records AS r
JOIN integrations AS i ON i.id = r.integration_id
JOIN organisations AS o ON o.id = i.organisation_id
WHERE i.is_active = TRUE
  AND r.kind IN ('github_commit', 'github_pr', 'jira_issue', 'calendar_event')
GROUP BY o.id, o.name, i.provider
ORDER BY o.id, i.provider;
```

[Models](backend/app/models), [migrations](backend/migrations) and [seed](backend/scripts/seed.py) are included. Seed creates roles and the initial Admin idempotently; it does not create provider activity or assessor accounts. Use approved demo providers or the isolated synthetic load fixture for assessment data.

## Run locally

Use Python 3.12, Node.js 22 or later and an empty PostgreSQL database. From the root, in PowerShell:

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Copy `backend/.env.example` to `backend/.env` **only if no configuration exists**, then fill these settings:

| Setting | Purpose |
| --- | --- |
| `DATABASE_URL` | Application PostgreSQL connection |
| `DIRECT_DATABASE_URL` | Direct PostgreSQL connection for migrations/advisory locks |
| `INITIAL_ADMIN_EMAIL` | Gmail/Workspace account to seed as Admin |
| `GOOGLE_CLIENT_ID` | DataHub's Google web client ID |
| `INTEGRATION_ENCRYPTION_KEY` | Stable Fernet key, same in API and worker |
| `APP_ENV` | `development` for local HTTP; production uses secure cookies |
| `CALENDAR_SERVICE_ACCOUNT_EMAIL` | Account with access to the shared calendar |

Both database URLs can use the same local database. Add `http://localhost:5173` to the Google client's allowed origins. Calendar needs Google application credentials able to impersonate its service account; AWS federation uses `GOOGLE_WORKLOAD_IDENTITY_AUDIENCE` when configured.

In the backend terminal:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In another terminal, from `frontend`:

```powershell
npm ci
npm run dev
```

In a third terminal, from `backend`:

```powershell
.\.venv\Scripts\python.exe -m scripts.sync_worker --watch --auto
```

Open `http://localhost:5173`. Sign in as Admin, create an organisation/team, invite users, connect providers, queue a sync and assign resources/identities. Keep secrets in environment configuration, never in committed examples.

## Tests, scans and evaluation

From `backend`, run `python -m pytest -q`. Default fixtures use SQLite and simulated external services. PostgreSQL fixtures use `DATAHUB_TEST_DATABASE_URL`: point it only at a separate migrated database named `datahub_test`, never production. Tests are in [backend/tests](backend/tests).

From `frontend`, run `npm run lint` and `npm run build`. From the root, run `python -m unittest discover -s infrastructure` for deployment sequencing checks. Dependency checks use `pip-audit` and `npm audit --audit-level=high` in their respective environments.

Historical local results on the separate capacity revisions were 89 backend tests with default fixtures, and 86 with PostgreSQL fixtures on the preceding revision. They do not certify this current main checkout. Frontend lint/build and infrastructure checks were also recorded earlier. Infrastructure tests mock commands, not live provisioning. **Current main-checkout check, 19 December 2026: 75 backend tests passed with default fixtures**, with one Mangum event-loop deprecation warning. No fresh PostgreSQL suite, frontend build or cloud verification was run for this documentation update.

The declared-dependency scan recorded zero known issues in 70 backend packages and none in frontend dependencies. A wider local tooling scan found issues outside declared project dependencies; the whole developer environment is not described as clean.

### Evaluation cases

These are observed regression/evaluation results, mostly controlled fixtures rather than a fresh live walkthrough.

| Case | Expected | Observed |
| --- | --- | --- |
| Admin/Manager/Member across two organisations | Different scopes | 4, 2 and 1 fixture records |
| Manager filters an unassigned team/organisation | No data | Zero rows |
| Cross-organisation resource assignment | Reject | HTTP 403 |
| Member branch filter with one-row page | Correct authorised totals | One commit and one PR counted; one displayed row |
| Jira projects share a board | Avoid duplicate collection | Board listed once; associations retained |
| Same board ID on different Jira sites | Keep data separate | Selected integration's issues only |
| Jira issue near midnight UTC | Correct date filter | Matching UTC day returned |
| Private/confidential/cancelled Calendar events | Skip in full collection | Only permitted event stored |
| Member attends two of three meetings | Only matching events | Two returned; attendee list withheld |
| Disable/re-enable user | Old session remains invalid | Previous session returned 401 |
| Queue same integration twice | One active job | First 202, duplicate 409 |
| Member requests audit history | Deny | HTTP 403 |
| CSV contains formula-like title | Safe authorised output | Scope preserved; formula prefix neutralised |
| Correct a Member identity | Recompute personal visibility | Only the newly mapped actor’s activity appeared |


## Design for 3,000 users

The requirement is an expected population of 3,000 people with usage assumptions. It does not explicitly require 3,000 requests arriving in the same instant.

| Assumption | Value |
| --- | --- |
| Registered users | 3,000 |
| Daily active users | 600, or 20% |
| Working days/month | 22 |
| Calls/active user/day | 100 |
| Monthly API calls | 600 × 22 × 100 = 1.32 million |
| Peak active sessions | 150, one request each per 15 seconds |
| Peak assumed request rate | 10 requests/second |

A separate local capacity revision, not included in this current main checkout, used a warm fixture with 3,000 accounts, 30 organisations, 300 teams, 90 integrations, 27,000 activity rows and 9,000 identities. The 150-session mixed test completed **600/600 requests, zero errors or scope-check failures, p95 56.68 ms** over 60 seconds. Its active sample was the first 150 accounts, not every tenant distribution.

The stronger coordinated burst used four local API workers: API 4 CPUs/2 GiB, generator 2 CPUs/1 GiB, DB 2 CPUs/1 GiB on the same host, with 40 warm-up calls. All 3,000 client tasks were in flight, but launches spread over several seconds.

| Historical local capacity-branch burst | Result |
| --- | --- |
| Workspace, 20-second timeout | 799/3,000 succeeded; 2,201 read timeouts |
| Workspace, 120-second timeout | 3,000/3,000 succeeded; p95 73.08 seconds |
| Mixed endpoints, 120-second timeout | 3,000/3,000 succeeded; p95 65.87 seconds |

Longer-deadline runs had zero failures under implemented checks. They still fail the five-second exploratory latency goal. A longer timeout is not a throughput fix and does not meet the frontend’s 15-second or configured API Lambda 30-second timeout.

The separate capacity revision included early connection release, reusable SQL structures, combined summaries, review pagination and an experimental per-process request limit. Those changes and its Docker lab scripts are **not in the current main checkout**. The results are historical evidence for that revision, not reproducible validation of this checkout or the public deployment.

The current checkout provides a simpler local read-only harness. Start the local API, supply synthetic/test account session tokens privately through `DATAHUB_TEST_SESSION_COOKIES`, then run from `backend`:

```powershell
python -m scripts.load_test --url http://127.0.0.1:8000 --vus 150 --duration-seconds 300 --interval-seconds 15
```

Use distinct test sessions to represent distinct users; the harness otherwise cycles the supplied cookies. Do not put their values in source or reports. This script does not seed 3,000 accounts or reproduce the separate mixed-endpoint lab. The 3,000-user assumptions remain the design target; repeat capacity validation against the intended submitted revision before claiming it is verified. No live Google login, browser rendering, concurrent provider sync or deployed-cloud capacity is established by these historical runs.

## Deployment and operations

The public application is already deployed on Vercel/AWS/Neon. Cloud Run scripts are an optional alternative, not the current production architecture.

[CI/CD](.github/workflows/ci-cd.yml) runs backend tests, infrastructure sequencing checks, frontend lint/build and dependency scans on pushes/PRs. After checks pass, pushes to `main` publish the backend image and update the two Lambda functions. GitHub OIDC supplies temporary deployment credentials. Vercel has a separate Git deployment integration.

[aws_lambda.py](infrastructure/aws_lambda.py) contains setup, image publishing, function updates, scheduling, Google federation and budget setup. [Dockerfile.lambda](Dockerfile.lambda) packages API/worker. Set the frontend API destination in [vercel.json](frontend/vercel.json), configure the production Google origin and supply both backend functions with required environment settings.

Source defaults: API 256 MB/30 seconds, worker 512 MB/five minutes, up to eight jobs per worker invocation. These are not freshly verified live settings. The earlier observed account concurrency quota was 10; review compute, quota and database connection budgets before a larger rollout.

AWS code releases do not automatically apply migrations. Back up first, run compatible Alembic migrations through the direct connection, then release dependent code. For rollback, use a known-good image and compatible frontend/schema. Keep the encryption key stable across API and worker.

| Monitor | Purpose |
| --- | --- |
| `/api/health`, `/api/health/db` | App and DB connection checks |
| Admin → Synchronisation | Job status, counts, duration and provider failures |
| CloudWatch `/aws/lambda/datahub-api` | API runtime errors |
| CloudWatch `/aws/lambda/datahub-sync` | Worker summaries/failures |
| Database/provider dashboards | Storage, connections, credentials, permissions and rate limits |

Empty Member view: check membership → successful sync → resource assignment → confirmed identity → filters. Stale data: check sync history/worker logs. Slow requests: measure database waits, SQL time, cold starts and API resources before increasing concurrency.

Infrastructure config retains logs for three days and two ECR images. A US$0.75 monthly budget alerts at 50%, 80% and 100%; it does not stop spending. Review actual bills, credential rotation and storage growth. Automatic latency/failure/freshness alarms and a tested restore procedure remain improvements, not completed controls.


## Decisions and AI working log

These are implementation choices and assumptions, not stakeholder approvals.

| Decision | Reason / trade-off |
| --- | --- |
| PostgreSQL shared database | Related data and consistent transactions; schema updates need migrations |
| Raw and processed separation | Retry processing without re-fetching; more storage/privacy responsibility |
| Separate API and worker | Browsing avoids provider latency; data is a snapshot |
| Explicit resource/identity mappings | Avoid guessed access; requires Admin setup |
| Lambda, Vercel and Neon | Low idle administration; cold starts and separate releases need care |
| Rule-based insights/assistant | Explainable, no model API cost; limited question understanding |
| Shared modules and DB-backed queue | Practical for one developer; DB/worker throughput needs monitoring |

AI helped with code, tests, troubleshooting and documentation; Lovable was also used for UI work. Three useful instructions were: check role visibility and why a Member view is empty; fit deployment to the assessment budget; keep frontend API functions/pages/components separate while improving sign-in and readability.

Two corrections were rejecting an over-budget ECS/load-balancer plan in favour of Lambda/Vercel, and correcting summaries that mixed local tests with live verification. The burst tests retain their actual deadlines/latency rather than being described as production success.

The local one-page Part C reflection covers these contributions/instructions, two mistakes, learning Lambda container deployment, stakeholder questions and another-week priorities. Lambda container deployment was a new technology in the working reflection: learning used AWS documentation, the Dockerfile and the release script to understand image entrypoints, memory and timeout settings. The owner must verify this personal account and understand submitted code. The reflection's earlier test count is historical; later figures are above.

