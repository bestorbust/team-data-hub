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


def collect_github(provider, cursor=None):

    account = provider.config["account"]

    since = cursor or (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()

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
            {"state": "all", "sort": "updated", "direction": "desc"}
        ):
            if cursor and pr.get("updated_at"):
                updated = datetime.fromisoformat(pr["updated_at"].replace("Z", "+00:00"))
                checkpoint = datetime.fromisoformat(cursor.replace("Z", "+00:00"))
                if updated < checkpoint:
                    break
            yield record("github_pr", repo_key, pr["id"], pr)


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


def collect_jira(provider, cursor=None):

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

        updated_clause = " AND updated >= -1d" if cursor else ""
        params = {
            "jql": f"project = {project_id}{updated_clause} ORDER BY updated DESC",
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


def collect_calendar(provider, cursor=None):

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
    if cursor:
        params["updatedMin"] = cursor
        params["showDeleted"] = "true"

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

            if event.get("status") == "cancelled" and not cursor:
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


def slack_pages(provider, method, params=None):
    cursor = None
    for _ in range(MAX_PAGES):
        result = provider.get(f"https://slack.com/api/{method}", headers=provider.headers(), params={**(params or {}), "limit": 200, **({"cursor": cursor} if cursor else {})})
        if not result.get("ok"):
            raise ProviderError("Slack API request failed")
        yield from result.get("members", result.get("channels", result.get("messages", [])))
        cursor = (result.get("response_metadata") or {}).get("next_cursor")
        if not cursor:
            return
    raise ProviderError("Slack pagination limit reached")


def collect_slack(provider, cursor=None):
    account = provider.config["account"]
    users = {user["id"]: user.get("real_name") or user.get("name") for user in slack_pages(provider, "users.list")}
    channels = slack_pages(provider, "conversations.list", {"types": "public_channel,private_channel", "exclude_archived": "true"})
    for channel in channels:
        channel_key = f"channel:{channel['id']}"
        yield record("slack_channel", channel_key, channel["id"], channel)
        params = {"channel": channel["id"]}
        if cursor:
            params["oldest"] = str(datetime.fromisoformat(cursor.replace("Z", "+00:00")).timestamp())
        for message in slack_pages(provider, "conversations.history", params):
            if message.get("subtype") == "channel_join" or not message.get("user"):
                continue
            payload = {**message, "author_name": users.get(message["user"]), "channel_name": channel.get("name")}
            yield record("slack_message", channel_key, message.get("ts", ""), payload)


def graph_pages(provider, url, params=None):
    for _ in range(MAX_PAGES):
        if not url:
            return
        result = provider.get(url, headers=provider.headers(), params=params)
        if not isinstance(result.get("value"), list):
            raise ProviderError("Invalid Microsoft Graph page")
        yield from result["value"]
        url = result.get("@odata.nextLink")
        params = None
    if url:
        raise ProviderError("Microsoft Graph pagination limit reached")


def collect_teams(provider, cursor=None):
    base = "https://graph.microsoft.com/v1.0"
    for team in graph_pages(provider, f"{base}/teams", {"$top": 100}):
        team_id = team["id"]
        team_key = f"team:{team_id}"
        yield record("teams_team", team_key, team_id, team)
        for channel in graph_pages(provider, f"{base}/teams/{team_id}/channels", {"$top": 100}):
            channel_key = f"{team_key}:channel:{channel['id']}"
            yield record("teams_channel", channel_key, channel["id"], channel)
            messages_url = f"{base}/teams/{team_id}/channels/{channel['id']}/messages"
            for message in graph_pages(provider, messages_url, {"$top": 50}):
                if cursor and message.get("lastModifiedDateTime", "") < cursor:
                    continue
                yield record("teams_message", channel_key, message["id"], message)


COLLECTORS = {
    "github": collect_github,
    "jira": collect_jira,
    "calendar": collect_calendar,
    "slack": collect_slack,
    "teams": collect_teams
}


def collect_data(provider_type, provider, cursor=None):

    collector = COLLECTORS[provider_type]

    return collector(provider, cursor)
