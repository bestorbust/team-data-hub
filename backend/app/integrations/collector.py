from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from app.integrations.base import ProviderError


MAX_PAGES = 30


def record(kind, resource, external_id, payload):
    return {
        "kind": kind,
        "resource_key": resource,
        "external_id": str(external_id),
        "payload": payload
    }


def github_pages(provider, path, params=None):

    for page in range(1, MAX_PAGES + 1):

        items = provider.get(
            f"{provider.BASE_URL}{path}",
            headers=provider.headers(),
            params={
                **(params or {}),
                "per_page": 100,
                "page": page
            }
        )

        if not isinstance(items, list):
            raise ProviderError("Invalid GitHub page")

        if not items:
            return

        yield from items

    raise ProviderError("GitHub pagination limit reached")


def collect_github(provider):

    account = provider.config["account"]

    since = (
        datetime.now(timezone.utc) - timedelta(days=90)
    ).isoformat()

    repositories = github_pages(
        provider,
        f"/orgs/{account}/repos",
        {"type": "all"}
    )

    for repo in repositories:

        repo_key = f"repo:{repo['id']}"

        path = f"/repos/{repo['full_name']}"

        yield record(
            "github_repo", repo_key,
            repo["id"], repo
        )

        for branch in github_pages(
            provider, f"{path}/branches"
        ):

            name = branch["name"]

            yield record(
                "github_branch", repo_key,
                name, branch
            )

            branch_key = f"{repo_key}:branch:{name}"

            for commit in github_pages(
                provider,
                f"{path}/commits",
                {"sha": name, "since": since}
            ):

                yield record(
                    "github_commit", branch_key,
                    commit["sha"], commit
                )

        for pr in github_pages(
            provider,
            f"{path}/pulls",
            {"state": "all"}
        ):

            yield record(
                "github_pr", repo_key,
                pr["id"], pr
            )


def jira_offset_pages(provider, path):

    start = 0

    for _ in range(MAX_PAGES):

        result = provider.get(
            f"{provider.base_url()}{path}",
            auth=provider.authentication(),
            params={
                "startAt": start,
                "maxResults": 50
            }
        )

        items = result["values"]

        yield from items

        start += len(items)

        if (
            not items
            or result.get("isLast")
            or start >= result.get("total", float("inf"))
        ):
            return

    raise ProviderError("Jira pagination limit reached")


def collect_jira(provider):

    projects = jira_offset_pages(
        provider, "/rest/api/3/project/search"
    )

    for project in projects:

        project_id = str(project["id"])

        if not project_id.isascii() or not project_id.isdigit():
            raise ProviderError("Invalid Jira project ID")

        project_key = f"project:{project_id}"

        yield record(
            "jira_project", project_key,
            project_id, project
        )

        params = {
            "jql": (
                f"project = {project_id} "
                "ORDER BY updated DESC"
            ),
            "maxResults": 100,
            "fields": (
                "summary,status,priority,assignee,"
                "reporter,created,updated,duedate,"
                "issuetype,project"
            )
        }

        for _ in range(MAX_PAGES):

            result = provider.get(
                f"{provider.base_url()}/rest/api/3/search/jql",
                auth=provider.authentication(),
                params=params
            )

            for issue in result["issues"]:

                yield record(
                    "jira_issue", project_key,
                    issue["id"], issue
                )

            token = result.get("nextPageToken")

            if not token:
                if result.get("isLast") is False:
                    raise ProviderError("Missing Jira page token")
                break

            params["nextPageToken"] = token

        else:
            raise ProviderError("Jira issue pagination limit reached")

    # A board can span projects. Fetch it once for the entire site.
    for board in jira_offset_pages(provider, "/rest/agile/1.0/board"):
        board_id = str(board["id"])
        if not board_id.isascii() or not board_id.isdigit():
            raise ProviderError("Invalid Jira board ID")

        board_key = f"board:{board_id}"
        yield record("jira_board", board_key, board_id, board)

        for issue in jira_board_issues(provider, board_id):
            yield record("jira_board_issue", board_key, issue["id"], issue)


def jira_board_issues(provider, board_id):

    params = {
        "maxResults": 100,
        "fields": "key"
    }

    seen_tokens = set()

    for _ in range(MAX_PAGES):

        result = provider.get(
            f"{provider.base_url()}/rest/software/1.0/board/{board_id}/issue",
            auth=provider.authentication(),
            params=params
        )

        for issue in result["issues"]:
            yield issue

        token = result.get("nextPageToken")

        if not token:

            if result.get("isLast") is False:
                raise ProviderError(
                    "Missing Jira board page token"
                )

            return

        if token in seen_tokens:
            raise ProviderError(
                "Repeated Jira board page token"
            )

        seen_tokens.add(token)

        params["nextPageToken"] = token

    raise ProviderError(
        "Jira board pagination limit reached"
    )


def collect_calendar(provider):

    account = provider.config["account"]

    resource = f"calendar:{account}"

    calendar_id = quote(account, safe="")

    base = "https://www.googleapis.com/calendar/v3"

    headers = {
        "Authorization": f"Bearer {provider.access_token()}"
    }

    calendar = provider.get(
        f"{base}/calendars/{calendar_id}",
        headers=headers
    )

    yield record(
        "calendar_resource", resource,
        account, calendar
    )

    now = datetime.now(timezone.utc)

    params = {
        "timeMin": (now - timedelta(days=90)).isoformat(),
        "timeMax": (now + timedelta(days=90)).isoformat(),
        "singleEvents": "true",
        "showDeleted": "false",
        "maxResults": 250
    }

    for _ in range(MAX_PAGES):

        result = provider.get(
            f"{base}/calendars/{calendar_id}/events",
            headers=headers,
            params=params
        )

        if result.get("accessRole") not in {
            "reader", "writer", "owner"
        }:
            raise ProviderError("Calendar read access required")

        for event in result["items"]:

            if event.get("visibility") in {
                "private", "confidential"
            }:
                continue

            if event.get("status") == "cancelled":
                continue

            yield record(
                "calendar_event", resource,
                event["id"], event
            )

        token = result.get("nextPageToken")

        if not token:
            return

        params["pageToken"] = token

    raise ProviderError("Calendar pagination limit reached")


COLLECTORS = {
    "github": collect_github,
    "jira": collect_jira,
    "calendar": collect_calendar
}


def collect_data(provider_type, provider):

    collector = COLLECTORS[provider_type]

    return collector(provider)
