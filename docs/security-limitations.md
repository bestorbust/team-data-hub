# Security and known limitations

## Controls in place

- Google sign-in is verified server-side. Sessions are random, stored as hashes,
  HTTP-only, SameSite strict and time-limited. Editing a sign-in email revokes
  existing sessions.
- Provider credentials are encrypted at rest. Credentials and raw payloads are
  not returned by integration or workspace APIs.
- Organization, team, resource and identity checks run before workspace filters,
  counts, assistant answers or CSV output are built.
- Members require a matching external identity and assigned resource. Managers
  see only resources assigned to their teams. Administrative changes are audited.
- Provider webhooks are authenticated, body-size limited and treated as refresh
  hints. The callback body is discarded.
- External links require HTTPS in the frontend. Exported cells that could be
  interpreted as spreadsheet formulas are prefixed safely.

## Limitations to review

- A production GCP service and production OAuth origin are not deployed. The
  new schema migration must be applied before running this version against an
  existing database.
- Slack and Teams code is implemented, but live connections require workspace
  tokens, Microsoft Entra app credentials and administrator-approved scopes.
  Confirm channel privacy and retention policy before enabling them.
- The workplace assistant uses deterministic rules and keyword matching. It is
  not a generative language model and can miss paraphrased requests.
- Google Tasks are not collected. The agenda combines Calendar events and Jira
  deadlines.
- Provider APIs impose history, permission and rate limits. Slack thread replies
  and Microsoft Teams message replies are not collected as separate records.
- Teams channel message listing currently scans the channel pages during a sync;
  it does not yet use Microsoft Graph change notifications for incremental fetch.
- The local load-test harness has not been run with 150 concurrent sessions.
  The small-snapshot timing measurement is not a 3,000-user capacity result.
- Audit history is available to platform administrators; the audit table has no
  automatic retention or archive policy yet.
- The CSV export caps a single request at 20,000 records. Use narrower filters
  for larger exports.
- A deployment availability window, public live URL and recorded demonstration
  still need to be completed after a production release.
