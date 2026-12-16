# Running DataHub on Cloud Run

The web service serves React and FastAPI from one HTTPS origin. A migration job
and a scheduled sync job use that same image. The database must accept
connections from the runtime and support direct PostgreSQL sessions for locks.

## First release

1. Select a dedicated project with [billing enabled](https://cloud.google.com/run/docs/quickstarts/deploy-container).
   Set a budget alert in Cloud Billing. Confirm the target region, the database
   backup and the Google account that will administer the app.
2. Install Docker and the Google Cloud CLI. Authenticate the CLI as a project
   administrator. Review `backend/.env` locally. Setup reads the six service
   values specified in [the deployment script](../infrastructure/cloud_run.py).
   It creates missing secrets in Secret Manager through standard input. It leaves
   existing secret versions untouched. Use the original encryption key for an
   existing database.
3. From the repository root, set the project and region below. Run one command
   at a time and stop if any command fails. The example uses Mumbai.

```powershell
$project = 'your-project-id'
$region = 'asia-south1'
$python = '.\backend\.venv\Scripts\python.exe'
& $python infrastructure/cloud_run.py check --project $project --region $region
& $python infrastructure/cloud_run.py setup --project $project --region $region
& $python infrastructure/cloud_run.py release --project $project --region $region --tag (git rev-parse HEAD)
& $python infrastructure/cloud_run.py schedule --project $project --region $region
```

Setup enables APIs, creates a Docker repository and service accounts, and
grants the runtime access to the named secrets and calendar impersonation.
The release publishes an image, resolves its digest and waits for migrations
and seeding before deploying the worker and web service. The HTTPS endpoint
is public so users can reach Google Sign-In. Workspace and admin data still
require a session. Register the printed origin in the Google OAuth web client.
Same-origin requests need no extra CORS allowlist.

Cloud Scheduler [invokes the sync job](https://cloud.google.com/run/docs/execute/jobs-on-schedule)
every five minutes. Each invocation processes queued work, recovers stale jobs
and schedules integrations due for their 30-minute refresh. Manual requests
can therefore wait up to five minutes before a worker checks the queue.

## Continuous delivery

After the first working release, configure [GitHub OIDC federation](https://github.com/google-github-actions/auth)
for the specific repository and `refs/heads/main`. Restrict the provider to the
repository owner and repository IDs. Allow the trusted principal to impersonate
a dedicated deployer. Grant that deployer write access to the DataHub Artifact
Registry repository, Cloud Run deployment and job execution permissions and
permission to act as the runtime service account. Keep setup privileges separate.

Configure GitHub repository variables `GCP_PROJECT_ID`, `GCP_REGION`,
`GCP_WORKLOAD_IDENTITY_PROVIDER` and `GCP_DEPLOYER`. Set
`DATAHUB_DEPLOY_ENABLED=true` only when the production environment is ready.
The release job runs on pushes to main after both test and scan jobs pass.
Pull requests cannot trigger deployment. No service account key is needed in Git.

## Safety and operations

### Collaboration provider setup

- Slack needs a bot token with `auth.test`, `users:read`, `channels:read`,
  `groups:read` and `channels:history` access. Invite the app to each private
  channel to collect it. Assign discovered channel resources to teams and map
  each member's exact Slack user ID.
- Microsoft Teams uses an Entra application client ID, tenant ID and client
  secret. Grant Graph application permissions for team, channel and channel
  message reads, then obtain tenant administrator consent. Assign discovered
  team or channel resources and map member Entra user IDs.
- Both credentials are encrypted at rest. Members need a resource assignment
  and a matching identity. Managers can see assigned resources. Review workspace
  policies before connecting private channels.
- Webhook secrets are shown once. Set the secret in the GitHub or Jira webhook
  configuration. The receiver verifies the provider's HMAC signature header.
  Rotate a secret if it is lost. Bodies are size-limited and discarded after
  verification.
- Incremental refresh merges changed records. Full reconciliation runs at least
  every 24 hours to repair missed changes and deletions. Provider limits still apply.

- Keep local environment files, downloaded credentials and build credentials
  out of Git and Docker. Provider tokens are encrypted with Fernet. Protect
  backups and database access because the raw provider payloads contain
  workplace data. Changing the encryption key requires re-encrypting stored tokens.
- Validate Google credentials on the server and invite users before sign-in.
  Check the person's provider identity before assigning it. An observed name
  is a suggestion. Account IDs and team resource assignments determine access.
- Validate provider configuration and filters server-side. Treat titles and
  issue text as untrusted text. React escapes displayed strings. External links
  use HTTPS. The insight rules operate on rows after access checks.
- Check `/api/health` for process availability and `/api/health/db` for database
  connectivity. Monitor HTTP 5xx rates, latency, job failures, queue age and
  provider freshness. Configure operational alerts in Cloud Monitoring after deployment.
- For missing records, check **Sync** for the last successful refresh, then
  **Access** for resources and identity matches. Check the job ID in the Cloud Run
  execution logs. Inspect Scheduler delivery and invocation permissions if jobs
  stay queued. The worker leaves the previous processed snapshot visible on failure.
- For a failed release, check migration logs before retrying. Restore service
  traffic and the worker image to the previous digest only after confirming
  database compatibility. Test any schema rollback against a backup first.
