# DataHub

DataHub is a multi-tenant workplace data integration platform that brings information from GitHub, Jira and Google Calendar into a single workspace.

I built DataHub to help people working across organisations and teams access relevant information without switching between multiple platforms.

The application collects data from providers, stores raw and processed data separately, and displays information based on the user's role and permissions.

**Live Application:** https://team-data-hub.vercel.app/

**GitHub:** https://github.com/bestorbust/team-data-hub

## 1. Sign-In and Access

DataHub uses Google Sign-In. There is no separate password or public registration.

For assessment access, Google email addresses can be shared with me privately. I can invite the accounts and assign their roles before sign-in.

| Role | Permissions |
|---|---|
| Admin | Manage organisations, teams, users, integrations, resource assignments and identity mappings. View collected activity and audit history. |
| Manager | View activity from resources assigned to their teams. |
| Member | View their own activity within assigned team resources. |

A user can belong to multiple teams and have different roles in different teams.

Members need both a team resource assignment and a matching provider identity. Managers do not require a personal provider identity mapping.

All permissions are checked in the backend before returning data.

## 2. Features

### Core Features

- Google Sign-In and role-based access control.
- Multiple organisations, teams and users.
- GitHub repositories, branches, commits and pull requests.
- Jira projects, boards and issues.
- Google Calendar events.
- Separate raw and processed data storage.
- Automatic and manual provider synchronisation.
- Provider-specific dashboards, filters, search and activity summaries.
- Sync history and failure tracking.

### Additional Features

- **Team Insights:** Overdue Jira issues, long-open pull requests and upcoming meetings.
- **Cross-provider linking:** Connects GitHub activity and meetings with Jira issues using issue keys.
- **Unified Agenda:** Combines upcoming meetings and task deadlines.
- **Workplace Assistant:** Answers common questions using authorised data and keyword-based rules without an external LLM.
- **CSV Export:** Exports filtered and authorised records.
- **Access Review:** Helps identify missing resource and identity mappings.
- **Audit History:** Tracks selected administrative changes.
- **Webhooks:** Supports GitHub and Jira callbacks to queue refreshes.
- **Incremental Sync:** Collects changed data where supported to reduce unnecessary provider requests.

The codebase also includes Slack and Microsoft Teams integration support. The three primary providers used for assessment are GitHub, Jira and Google Calendar.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python 3.12, FastAPI |
| Database | PostgreSQL — Neon |
| ORM | SQLAlchemy |
| Database migrations | Alembic |
| Authentication | Google Identity Services |
| Cloud compute | AWS Lambda |
| Container registry | Amazon ECR |
| Scheduling | Amazon EventBridge |
| Monitoring | Amazon CloudWatch |
| Frontend hosting | Vercel |
| CI/CD | GitHub Actions |
| Containerisation | Docker |
| Testing | Pytest |

## 4. Architecture

```mermaid
flowchart LR
    User[User] --> Web[React Frontend - Vercel]
    Web -->|API Requests| API[FastAPI - AWS Lambda]
    API --> Google[Google Identity]
    API --> DB[(Neon PostgreSQL)]

    Schedule[Amazon EventBridge] --> Worker[Lambda Sync Worker]
    Worker --> GitHub[GitHub]
    Worker --> Jira[Jira]
    Worker --> Calendar[Google Calendar]
    Worker --> DB

    CI[GitHub Actions] --> ECR[Amazon ECR]
    ECR --> API
    ECR --> Worker

    API --> Logs[CloudWatch]
    Worker --> Logs
```

I separated the API and background worker so that users can access the dashboard without waiting for external provider requests.

The frontend communicates with FastAPI through the `/api` rewrite configured in Vercel. This also keeps session cookies and API requests on the same browser origin.

The API and worker use the same backend codebase but run as separate Lambda functions.

## 5. Data Collection and Processing

The data pipeline has four stages:

```mermaid
flowchart LR
    A[External Providers] --> B[Collection]
    B --> C[(Raw Data)]
    C --> D[Processing]
    D --> E[(Processed Data)]
    E --> F[Permission Checks]
    F --> G[Web Dashboard]
```

1. The collector fetches data from provider APIs.
2. Original API payloads are stored in `raw_provider_data`.
3. The processor converts them into a common format.
4. Processed records are stored in `provider_records`.
5. The backend applies access permissions, filters and pagination.
6. The frontend displays the authorised records.

Collection, storage, processing and presentation are separated so that they can be tested independently.

### Automatic Synchronisation

- EventBridge invokes the cloud worker every five minutes.
- Integrations normally become eligible for automatic refresh every 30 minutes.
- Incremental collection is used where supported.
- Full reconciliation becomes due at least every 24 hours.
- Admins can manually queue refreshes.
- Database locks prevent overlapping syncs for the same integration.
- Failed refreshes preserve the previous processed view.

## 6. Database Design

I chose PostgreSQL because DataHub contains related entities such as organisations, teams, users, integrations and permissions.

PostgreSQL provides foreign keys, transactions, constraints and indexing, which help maintain data consistency and tenant separation.

```mermaid
erDiagram
    USERS ||--o{ ORGANISATION_MEMBERSHIPS : joins
    ORGANISATIONS ||--o{ ORGANISATION_MEMBERSHIPS : contains
    ORGANISATIONS ||--o{ TEAMS : owns
    USERS ||--o{ TEAM_MEMBERSHIPS : joins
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

Composite foreign keys help prevent invalid cross-organisation assignments.

### Indexing

Indexes cover:

- Provider integration, resource and record type.
- User and external identity lookups.
- Team resource assignments.
- Sync job status.
- Audit organisation and time.

For larger datasets, I would measure query performance before adding indexes on integration and event time. Additional indexes improve reads but also increase storage and write costs.

### Example SQL Query

The following query joins and aggregates stored activity by organisation and provider. It is an Admin reporting example.

```sql
SELECT
    o.name AS organisation,
    i.provider,
    COUNT(*) AS activity_count
FROM provider_records r
JOIN integrations i
    ON r.integration_id = i.id
JOIN organisations o
    ON i.organisation_id = o.id
WHERE i.is_active = TRUE
  AND r.kind IN (
      'github_commit',
      'github_pr',
      'jira_issue',
      'calendar_event'
  )
GROUP BY o.id, o.name, i.provider
ORDER BY o.name, i.provider;
```

Database models, migration scripts and the initial Admin seed script are included in the backend.

- [Database models](backend/app/models)
- [Alembic migrations](backend/migrations)
- [Seed script](backend/scripts/seed.py)

The seed script creates roles and the initial Admin. Demo organisations, teams, users and provider activity are configured separately.

## 7. Project Structure

```text
team-data-hub/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── auth/
│   │   ├── integrations/
│   │   ├── models/
│   │   ├── services/
│   │   ├── workers/
│   │   └── entrypoints/
│   ├── migrations/
│   ├── scripts/
│   └── tests/
├── frontend/
│   └── src/
│       ├── api/
│       ├── components/
│       ├── pages/
│       ├── styles/
│       └── types/
├── infrastructure/
├── docs/
├── .github/workflows/
├── Dockerfile
├── Dockerfile.lambda
└── README.md
```

## 8. Run Locally

### Prerequisites

- Python 3.12
- Node.js 22 or later
- PostgreSQL
- Google OAuth client
- Provider credentials with required read permissions

### Clone the Repository

```powershell
git clone https://github.com/bestorbust/team-data-hub.git
cd team-data-hub
```

### Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Create a `.env` file using `backend/.env.example` as a reference.

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Application database connection |
| `DIRECT_DATABASE_URL` | Migrations and advisory locks |
| `GOOGLE_CLIENT_ID` | Google Sign-In client ID |
| `INITIAL_ADMIN_EMAIL` | Initial Admin account |
| `INTEGRATION_ENCRYPTION_KEY` | Provider credential encryption |
| `APP_ENV` | Set to `development` locally |
| `CALENDAR_SERVICE_ACCOUNT_EMAIL` | Google Calendar access |

Configure `http://localhost:5173` as an allowed JavaScript origin in the Google OAuth client.

Google Calendar also requires application credentials that can impersonate the configured service account.

Apply migrations and create the initial Admin:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed
```

Start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Backend: http://localhost:8000

API documentation: http://localhost:8000/docs

### Frontend Setup

Open another terminal from the project root:

```powershell
cd frontend
npm ci
npm run dev
```

Frontend: http://localhost:5173

### Background Worker

Open another terminal from the project root:

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.sync_worker --watch --auto
```

### Initial Application Setup

1. Sign in using the seeded Admin account.
2. Create organisations and teams.
3. Invite users and assign roles.
4. Connect GitHub, Jira and Google Calendar.
5. Queue provider synchronisation.
6. Assign provider resources to teams.
7. Map external identities for Members.

## 9. Testing and Evaluation

Backend tests cover authentication, role separation, tenant isolation, data collection, processing, synchronisation and deployment logic.

Run backend tests:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Run frontend checks:

```powershell
cd frontend
npm run lint
npm run build
```

Run infrastructure checks from the project root:

```powershell
python -m unittest discover -s infrastructure
```

On 19 December 2026, the current main checkout passed **75 backend tests** using the default test fixtures, with one Mangum deprecation warning.

The default fixtures use SQLite and simulated external services. A separate PostgreSQL test database can be configured using `DATAHUB_TEST_DATABASE_URL`.

These tests do not replace live provider or production verification.

### Evaluation Cases

| Test | Expected | Actual |
|---|---|---|
| Role-based visibility | Different records for each role | Admin: 4, Manager: 2, Member: 1 |
| Unassigned team access | No records | Zero records |
| Cross-organisation resource assignment | Reject request | HTTP 403 |
| Branch filtering and pagination | Correct authorised totals | Passed |
| Shared Jira board collection | No duplicate boards | Passed |
| Same board ID across integrations | Keep records separate | Passed |
| UTC date filtering | Correct matching records | Passed |
| Private Calendar events | Exclude restricted events | Passed |
| Calendar attendee access | Return matching events only | Passed |
| Disabled user session | Reject old session | HTTP 401 |
| Duplicate sync request | Prevent duplicate active jobs | HTTP 409 |
| Member accessing audit history | Reject request | HTTP 403 |
| CSV formula-like content | Neutralise formulas | Passed |
| Updated identity mapping | Recalculate personal visibility | Passed |

### Failure and Weakness Cases

The following results were recorded on a separate local capacity-testing revision.

| Test | Expected | Actual | Limitation |
|---|---|---|---|
| 3,000-client workspace burst | Complete within 20 seconds | 799 succeeded; 2,201 timed out | Throughput insufficient for the burst |
| Workspace burst with extended timeout | P95 within 5 seconds | P95 73.08 seconds | High response latency |
| Mixed-endpoint burst | P95 within 5 seconds | P95 65.87 seconds | High latency under simultaneous load |

Increasing the timeout allowed more requests to complete but did not solve the performance issue.

These historical results do not represent the current main checkout or production capacity.

## 10. Design for 3,000 Users

I designed the application for an expected population of 3,000 registered users, not 3,000 simultaneous requests.

### Usage Assumptions

| Metric | Assumption |
|---|---|
| Registered users | 3,000 |
| Daily active users | 600 |
| Working days per month | 22 |
| API requests per active user per day | 100 |
| Monthly API requests | 1.32 million |
| Peak active sessions | 150 |
| Peak request rate | Approximately 10 requests/second |

### Scalability Approach

- Store provider snapshots instead of calling external APIs on every page request.
- Separate API requests from background synchronisation.
- Use database indexes and pagination.
- Use incremental collection where supported.
- Process multiple integration jobs concurrently.
- Use managed serverless compute and PostgreSQL.

A separate local capacity-testing revision completed 600 requests across 150 simulated sessions with zero errors and a P95 response time of 56.68 ms.

That result was obtained using local synthetic data and does not certify the current production deployment.

The observed AWS account concurrency quota is 10. Before supporting the full expected population, I would review this quota, database connection limits, query performance and worker throughput, and repeat load testing against the submitted revision.

## 11. Cloud Deployment and CI/CD

The application is deployed using:

| Service | Purpose |
|---|---|
| Vercel | React frontend |
| AWS Lambda — API | Backend requests |
| AWS Lambda — Worker | Provider synchronisation |
| Amazon ECR | Backend container images |
| Amazon EventBridge | Scheduled worker execution |
| Amazon CloudWatch | Logs and monitoring |
| Neon PostgreSQL | Managed database |
| AWS Budgets | Cost alerts |

### Deployment Pipeline

```mermaid
flowchart LR
    A[Git Push] --> B[GitHub Actions]
    B --> C[Tests and Scans]
    C --> D[Docker Build]
    D --> E[Amazon ECR]
    E --> F[Lambda Deployment]

    A --> G[Vercel Build]
    G --> H[Frontend Deployment]
```

GitHub Actions runs backend tests, infrastructure checks, dependency scans, frontend lint and build checks.

After successful checks on the main branch, the backend image is published to ECR and the Lambda functions are updated.

GitHub OIDC provides temporary AWS deployment credentials instead of permanent access keys.

Vercel deploys the frontend separately through its Git integration.

The deployment scripts are available in [infrastructure](infrastructure), and the workflow is available in [.github/workflows](.github/workflows).

Database migrations are applied separately before deploying changes that depend on a new schema.

## 12. Estimated Monthly Cloud Cost

The following is a provisional budget estimate for 3,000 registered users based on the usage assumptions above.

| Service | Estimated monthly cost |
|---|---:|
| AWS Lambda API and worker | $5–15 |
| Neon PostgreSQL | $20–50 |
| Vercel | $20–30 |
| ECR, CloudWatch and EventBridge | $1–5 |
| Network and additional usage | $0–10 |
| **Total estimated budget** | **$46–110/month** |

These are planning allowances rather than verified provider quotations. Actual costs depend on execution duration, memory, database compute, storage, network usage and subscription requirements.

For assessment traffic, I use available free allowances and credits to minimise costs.

An AWS monthly budget alert of $0.75 is configured with notifications at 50%, 80% and 100%. The alert does not automatically stop spending.

## 13. Security and Safety

- Credentials and environment configuration are excluded from the repository.
- Provider tokens are encrypted before database storage.
- Google identity credentials are verified in the backend.
- Session tokens are stored as hashes.
- Production session cookies use HTTP-only, Secure and SameSite settings.
- Backend permissions are applied before returning records, totals, insights or exports.
- Request inputs are validated using Pydantic and database constraints.
- GitHub and Jira webhook signatures are verified.
- CSV exports neutralise spreadsheet formula-like values.
- Provider data is treated as untrusted input.
- The workplace assistant does not send workplace information to an external AI service.

The application uses read-oriented provider integrations and does not modify external provider records.

## 14. Monitoring and Maintenance

| Monitoring method | Purpose |
|---|---|
| `/api/health` | Application health |
| `/api/health/db` | Database connectivity |
| CloudWatch API logs | Backend errors and execution details |
| CloudWatch worker logs | Sync execution and failures |
| Sync history | Job status, duration and record counts |
| Neon dashboard | Database usage and connections |
| AWS Budgets | Cloud spending |

### Troubleshooting

| Issue | Checks |
|---|---|
| Sign-in failure | Google configuration, invitation and account status |
| Empty Member dashboard | Team membership, resource assignment, identity mapping and filters |
| Stale provider data | Sync history, worker logs and provider credentials |
| Slow API requests | Database queries, connection waits, cold starts and concurrency |
| Failed deployment | GitHub Actions, ECR image and Lambda logs |

For maintenance, I would review failed jobs, database growth, provider credentials, dependencies and cloud costs regularly.

Before schema changes, I would back up the database and apply compatible migrations.

## 15. Decisions and Trade-offs

| Decision | Reason and trade-off |
|---|---|
| PostgreSQL instead of NoSQL | Related data and strong constraints; requires schema migrations |
| Shared database | Easier maintenance for one developer; requires strict tenant isolation |
| Separate raw and processed data | Supports reprocessing; increases storage requirements |
| Separate API and worker | Keeps provider latency away from browsing; introduces background job management |
| Database-backed queue | Avoids another managed service; queue throughput needs monitoring |
| Explicit identity mapping | Prevents guessed access; requires Admin configuration |
| Serverless deployment | Reduces infrastructure maintenance; introduces cold starts and quotas |
| Rule-based insights | Explainable and low-cost; limited compared with an LLM |

I made these choices to keep the application manageable for one developer while maintaining clear boundaries between collection, processing, access control and presentation.

### Questions and Assumptions

The main uncertainties I considered were:

- How much activity should each role be allowed to see?
- How frequently should provider data be refreshed?
- How many of the 3,000 registered users would be active simultaneously?
- How much historical provider data should be retained?

I assumed Managers should see assigned team resources, Members should see their own matching activity, and periodic synchronisation is sufficient for the current use case.

These are my implementation assumptions, not confirmed stakeholder decisions.

## 16. Known Limitations

- Provider information is based on stored snapshots rather than real-time data.
- Provider API permissions, rate limits and collection windows affect available records.
- Full historical snapshots are not retained.
- Lambda cold starts and database activation can increase response time.
- Current AWS concurrency limits restrict large simultaneous workloads.
- Production capacity for 3,000 users has not yet been validated.
- Some queries and access-review operations require further optimisation for larger datasets.
- The workplace assistant uses rules and keyword matching rather than an LLM.
- Automated latency and freshness alerts and a tested database restore procedure remain future improvements.

## 17. AI Usage

I used AI tools during development for architecture planning, implementation, debugging, testing, UI improvements and cloud deployment.

I reviewed the suggested changes, tested the application and corrected unsuitable approaches, including an initial deployment plan that did not fit my budget and performance summaries that mixed local results with production verification.

AI is used as a development tool. The application itself does not depend on a paid LLM service.

My separate one-page AI working log and reflection covers the instructions I gave AI, mistakes I identified, technologies I learned, stakeholder questions and future improvements.

## 18. Supporting Documentation

- [Evaluation Report](docs/evaluation.md)
- [Technology Decisions](docs/technology-decisions.md)
- [Operations Guide](docs/operations.md)
- [Security and Limitations](docs/security-limitations.md)
- [Database Diagram](docs/database-diagram.md)
- [User Linking Guide](docs/user-linking.md)

The demo video, assessor access details and one-page AI reflection are provided separately.