# Part C — AI usage reflection draft

> Review and rewrite this draft in your own words before submission.

I used an AI coding assistant to help inspect the existing DataHub code, explain
provider and role-access flows, propose implementation steps, and draft changes
to the API, React interface, tests and documentation. I reviewed the changes in
the repository and ran the backend suite, frontend lint and production build.
The assistant helped me find a date-ordering bug in the agenda and compatibility
issues in the worker tests, which I fixed before continuing.

The DataHub workplace assistant in this project does not call an external model
API. It uses deterministic rules and searches records only after authorization
checks. Provider credentials remain encrypted by the app. I used the coding
assistant during development and should describe that use, including the project
context shared with it, accurately in my final reflection.

AI output still needed human review. I checked that CSV and assistant responses
use the role-scoped query, inspected the webhook authentication logic, and noted
that Slack and Microsoft Teams live sync cannot be verified until app
credentials and tenant permissions are configured. I also left the GCP
deployment and 3,000-user load run unclaimed because those steps were not
performed.

For future work, I would ask for smaller code changes, check each provider's
official API and permission documentation, test role boundaries with separate
accounts, and record which results came from local tests versus a live service.
