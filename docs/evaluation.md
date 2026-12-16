# DataHub verification and remaining work

## Local results

The earlier 16 December 2026 baseline covered the then-current working tree. Its
57 backend tests passed on in-memory SQLite and on a disposable PostgreSQL 16
database. PostgreSQL passed schema comparison, migration rollback and upgrade,
and repeated seeding. The frontend passed lint and a production build.

For the current non-GCP changes, **66 backend tests pass on in-memory SQLite**.
Frontend lint and production build pass, Python compilation passes, and Alembic
reports one migration head. The current migration was not applied to the managed
database, and the latest schema was not checked on PostgreSQL because no separate
local PostgreSQL test database is configured. Slack and Teams were tested with
simulated provider responses, not live credentials.

Tests used synthetic data and simulated provider responses. The UI checks used
the built application with simulated HTTP responses in jsdom. They were run
separately from the backend suite. Four additional tests simulate cloud commands,
including a failed migration. They do not exercise Google Cloud permissions.
Production sign-in, cloud deployment and concurrent traffic remain unverified.

## Evaluation cases

| Case | Expected | Observed |
| --- | --- | --- |
| Admin, manager and member viewing two organisations | Return all activity, team activity and personal activity respectively | 4, 2 and 1 records |
| Manager queries a different organisation or team | Return no matching activity | Both filters returned zero rows |
| Admin assigns a resource across organisations | Reject the assignment | HTTP 403 |
| Member selects a GitHub branch | Include authorised commits and pull requests in totals, even on a one-row page | 1 commit and 1 pull request, only 1 row on page one |
| Two Jira projects share a two-page board | Read the board once and link both issues | One board listing, two issue pages and both associations |
| Same board number on two Jira sites | Keep results separate by integration | Only the selected site's two issues appeared |
| Jira issue created just before midnight UTC | Include it when both date bounds equal that day | Only the matching issue appeared |
| Calendar includes private, confidential and cancelled items | Skip these before raw storage | Only the calendar and one visible event were collected |
| Member attends two events, another person attends a third | Count only the member's events and hide attendee details | 2 events, 1 upcoming, no attendee list returned |
| Disable and re-enable a member | Require a fresh sign-in | Previous session returned HTTP 401 |
| Start the same sync twice | Accept one active job | First request returned 202, second returned 409 |
| Switch between provider pages and overview | Match the active tab, controls and query parameters | All three provider selections and the overview reset matched |
| Member opens Team Insights | Match an exact issue key in a commit, branch and calendar title without exposing another user's PR | Two GitHub changes and one meeting linked to the issue. The private PR was absent from the response |
| Two visible Jira sites share an issue key | Avoid suggesting a false relationship | No automatic link was made |
| Old draft, closed, recent and eight-day open PRs | Highlight only the long-open non-draft PR | One result with an explicit review request |
| Switch to a team with no accessible activity | Clear all previous insight cards | Empty state appeared without the previous team's issue key |
| Administrator checks external actors | Include calendar attendees and highlight identities absent from the snapshot | Suggestions included the attendee. The unmatched mapping was flagged and managers received HTTP 403 |
| Admin edits names, sign-in email and team roles | Validate edits and revoke sessions when an email changes | Names and roles updated, blank names failed, previous sessions returned 401 |
| Admin attempts to move a resource mapping across organisations | Preserve the old assignment on failure | HTTP 403, old mapping retained |
| Admin corrects a member identity | Recompute that member's visible activity using the new identity | Only the newly mapped actor's activity appeared |
| Filter Jira by work type as a member | Use the stored Bug/Task/Story/Epic value after access filtering | Only the requested type appeared and the outsider received zero rows |
| Admin saves existing values in team, user and resource editors | Preserve existing configuration and complete the save | The editors closed after saving and the resource editor displayed success |
| Admin filters the hosted Jira snapshot to Bug | Show the two stored bugs | Both bug rows appeared with their Bug labels |
| Apply migrations, roll back, reapply and seed twice | Recreate the schema and keep one initial admin | Schema check passed, rollback and reapply succeeded, second seed found the existing admin |
| Export a filtered CSV as a member | Include only authorized rows and neutralize spreadsheet formulas | Only the member's GitHub records appeared; a formula-like title was prefixed safely |
| Ask the workplace assistant as a member and an outsider | Use only the selected team's authorized records | Member received their overdue issue; outsider received no items |
| Assign Slack and Teams channels to a team | Give members only their mapped messages and managers all assigned-channel messages | Both provider role paths returned 1 member row, 2 manager rows and 0 outsider rows |
| Read audit history as a manager | Restrict administrative history to platform admins | Admin received audit records; manager received HTTP 403 |
| Send a signed and an invalid GitHub webhook | Queue one incremental refresh only after signature validation | Valid signature returned 202; invalid signature returned HTTP 401 |

## Failure cases and limitations

| Case | Expected | Observed and reason |
| --- | --- | --- |
| Jira returns an absent or repeated continuation token while more results are expected | Stop instead of saving incomplete board data | Collection raised a provider error. A complete board snapshot requires valid page tokens. |
| GitHub access fails partway through collection | Keep the last successful snapshot | Collection failed and the prior three raw rows could still be processed. The workspace retains older activity until a successful sync. |
| Jira omits one status category | Avoid giving an unreliable completion percentage | Of three issues, two were classified and one was done. The dashboard withholds the percentage because status names alone do not establish completion. |
| Find the final user in a directory of 3,000 | Reach account 3,000 without rendering the entire list | Search found the account and the list rendered 50 users per page. The client still downloads the whole directory in batches, so large directories may load slowly. |

The first three regressions reproduced during the review were duplicate Jira
board collection, inaccessible directory entries after the first 100 and old
sessions becoming usable after account reactivation. The tests for these now pass.

## Timing and capacity

A read-only check against managed PostgreSQL measured eight sequential calls to
the Team Insights service across three roles. Each call timed the access query
and Python processing with a monotonic timer. The median was **354 ms**, with a
range of 305–594 ms. This small snapshot had no cross-provider matches.
Network transit between the service process and database is included. HTTP,
sign-in and rendering are excluded. Repeat in the same region as the database
before deciding whether indexing or caching would help.

The directory trial assumes 3,000 registered accounts. A future load test
should measure 150 concurrent readers (5% of accounts), each making one request
every 15 seconds, plus a concurrent sync. That is about ten requests per second.
Measure error rates, database connection waits and the 95th percentile latency.
The directory test alone cannot establish that capacity.

For the test commands and service setup, see the [project README](../README.md).
