# Database diagram

```mermaid
erDiagram
  ORGANISATIONS ||--o{ TEAMS : contains
  USERS ||--o{ ORGANISATION_MEMBERSHIPS : joins
  ORGANISATIONS ||--o{ ORGANISATION_MEMBERSHIPS : has
  USERS ||--o{ TEAM_MEMBERSHIPS : assigned
  TEAMS ||--o{ TEAM_MEMBERSHIPS : includes
  ORGANISATIONS ||--o{ INTEGRATIONS : connects
  INTEGRATIONS ||--o{ RAW_PROVIDER_DATA : collects
  INTEGRATIONS ||--o{ PROVIDER_RECORDS : normalises
  INTEGRATIONS ||--o{ SYNC_RUNS : refreshes
  TEAMS ||--o{ TEAM_RESOURCE_ACCESS : receives
  INTEGRATIONS ||--o{ TEAM_RESOURCE_ACCESS : scopes
  USERS ||--o{ EXTERNAL_IDENTITIES : maps
  INTEGRATIONS ||--o{ EXTERNAL_IDENTITIES : identifies
  USERS ||--o{ AUTH_SESSIONS : signs_in
  USERS ||--o{ AUDIT_LOGS : performs
  ORGANISATIONS ||--o{ AUDIT_LOGS : scopes
```

`team_memberships` and `team_resource_access` carry the organisation ID so the
database can reject cross-organisation assignments. `provider_records` and raw
payloads are partitioned logically by integration ID. Access queries join the
record's integration to an assigned resource and, for members, a confirmed
provider identity.
