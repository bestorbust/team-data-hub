# Demo records and role checks

## Provider records

The 16 December demo adds synthetic records with explicit DEMO labels.

- Three draft PRs, each with two commits, in the DataHub-demo backend, payment
  and frontend repositories. These add documentation and JSON scenarios.
- BACK1-6 is a Task for regression verification. Its past due date is deliberate
  so the overdue rule can be demonstrated.
- BACK1-7 is a Bug for duplicate payment deliveries.
- BACK1-8 is a Story for a readable activity timeline.
- Engineering has a member-invited refresh-token review and a separate payment
  walkthrough without member guests.
- Events has an invited regression sign-off meeting for the other organisation.
- Two personal Google Tasks contain regression and payment review checklists.
  Google Tasks are a separate service and are not collected by the Calendar
  events connector. They remain visible in Google Calendar's Tasks view.

## Expected access

DataHub / Backend Engineering has all three demo repositories, its Engineering
calendar and BACK1 through its own Jira connection. DataHub2 keeps its existing
Jira connection and resource mappings.

The Backend Engineering manager's refreshed workspace showed 23 records.
Those comprised eight Jira issues, nine commits, three pull requests and three
calendar events. The manager could see one overdue issue, two upcoming meetings
and six GitHub changes linked to Jira. The new PRs are drafts created today, so
none should qualify as a long-open non-draft pull request.

Direct requests for the other organisation returned no records. The manager
was denied access to the admin users endpoint. Individual member views require
their own confirmed identities, team assignments and matching activities. A
member must not inherit the manager's view.

## Readability

The workspace displays Jira keys, work types, pull request numbers and shorter
dates. Shared calendar account IDs are shown as named calendar organisers.
Names, titles and issue keys come from the source records. Draft status does
not imply that a change has been reviewed or merged.
