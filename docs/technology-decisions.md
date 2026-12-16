# Technology decision log

## 1. FastAPI with React and TypeScript

**Decision:** keep a small Python API for provider access and a React client for
workspace views. The Docker image serves the built client and API from one HTTPS
origin. **Reason:** this keeps session handling, validation and provider tokens
on the server while avoiding a separate frontend deployment origin. **Tradeoff:**
larger frontend changes require a full image build.

## 2. PostgreSQL with SQLAlchemy and Alembic

**Decision:** store tenant entities and sync state in PostgreSQL, model access
with relational constraints, and use Alembic for schema changes. **Reason:**
role and tenant assignments need transaction-safe relationships. **Tradeoff:**
schema changes must be deployed before code that uses new columns.

## 3. Separate raw and processed provider records

**Decision:** retain the latest provider payload separately from normalized
activity. **Reason:** normalization can be retried without another provider
request, and failed refreshes keep the last good workspace snapshot. **Tradeoff:**
raw payload retention increases storage and requires strict database access.

## 4. Full snapshots with incremental refresh and periodic reconciliation

**Decision:** use provider update cursors for routine refreshes, merge changed
records, and perform a full reconciliation at least every 24 hours. **Reason:**
routine syncs fetch fewer changed items while the full pass repairs missed or
deleted records. **Tradeoff:** some providers do not expose equivalent change
filters, so their incremental mode can still scan more pages.

## 5. Explicit resource and identity mappings

**Decision:** require an administrator to assign provider resources to teams
and confirm member identities. **Reason:** a matching account name is not proof
of identity, and resource membership alone must not grant member access.
**Tradeoff:** initial setup requires an access review.

## 6. Rule-based insights and workplace assistant

**Decision:** derive cross-provider links from exact Jira keys and answer common
questions from already-authorized records, without sending workplace content to
an external AI service. **Reason:** the feature remains auditable and works
without a paid model API. **Tradeoff:** it does not interpret open-ended language
as broadly as a generative assistant.

## 7. Webhooks queue refreshes instead of ingesting payloads

**Decision:** verify a per-integration secret and queue a provider sync. **Reason:**
the provider API remains the source of truth and webhook bodies are not stored.
**Tradeoff:** a webhook is a refresh hint, not immediate event-level processing.

## 8. No cloud deployment in this change

The Docker image and Cloud Run deployment workflow remain the planned production
path. The deployment is deferred until the GCP project has billing and the
production secrets, OAuth origin, and database backup are confirmed.
