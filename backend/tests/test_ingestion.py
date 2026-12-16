from types import SimpleNamespace

from app.integrations.collector import (
    collect_calendar, collect_jira, collect_slack, collect_teams, github_pages, jira_board_issues
)
from app.integrations.processor import process_records
import httpx
import pytest

from app.integrations.github import GitHubProvider
from app.integrations.base import ProviderError

import app.integrations.base as base

def test_github_pagination():

    class FakeProvider:

        BASE_URL = "https://api.github.com"

        def headers(self):
            return {}

        def get(self, url, headers, params):

            pages = {
                1: [{"id": 1}, {"id": 2}],
                2: [{"id": 3}],
                3: []
            }

            return pages[params["page"]]

    records = list(
        github_pages(
            FakeProvider(),
            "/orgs/demo/repos"
        )
    )

    assert len(records) == 3


def test_jira_processing():

    raw = SimpleNamespace(
        integration_id=1,
        kind="jira_issue",
        resource_key="project:100",
        external_id="123",
        payload={
            "key": "BACK-1",
            "fields": {
                "summary": "Fix login",
                "status": {
                    "name": "In Progress"
                }
            }
        }
    )

    integration = SimpleNamespace(
        configuration={
            "account": "https://example.atlassian.net"
        }
    )

    result = process_records(
        [raw], integration
    )[0]

    assert result["title"] == "Fix login"
    assert result["status"] == "In Progress"


def test_slack_sync_collects_channel_resources_and_member_messages():
    class Slack:
        config = {"account": "T123"}
        def headers(self): return {}
        def get(self, url, headers, params=None):
            if url.endswith("users.list"):
                return {"ok": True, "members": [{"id": "U123", "real_name": "Example Member"}]}
            if url.endswith("conversations.list"):
                return {"ok": True, "channels": [{"id": "C123", "name": "backend", "is_private": False}]}
            return {"ok": True, "messages": [{"ts": "1770000000.000001", "user": "U123", "text": "Fix BACK1-5"}]}

    collected = list(collect_slack(Slack()))
    channel, message = collected
    assert channel["kind"] == "slack_channel"
    assert message["kind"] == "slack_message"
    normal = process_records([
        SimpleNamespace(integration_id=1, kind=message["kind"], resource_key=message["resource_key"],
                        external_id=message["external_id"], payload=message["payload"])
    ], SimpleNamespace(configuration={"account": "T123"}))[0]
    assert normal["actor"] == "U123"
    assert normal["details"]["author_name"] == "Example Member"
    assert "BACK1-5" in normal["title"]


def test_teams_sync_collects_team_channel_and_messages():
    class Teams:
        def headers(self): return {}
        def get(self, url, headers, params=None):
            if url.endswith("/teams"):
                return {"value": [{"id": "team-1", "displayName": "Backend"}]}
            if url.endswith("/channels"):
                return {"value": [{"id": "channel-1", "displayName": "General"}]}
            return {"value": [{"id": "message-1", "from": {"user": {"id": "user-1", "displayName": "Member"}},
                                "body": {"content": "Fix BACK1-5"}, "createdDateTime": "2026-12-16T10:00:00Z"}]}

    collected = list(collect_teams(Teams()))
    assert [row["kind"] for row in collected] == ["teams_team", "teams_channel", "teams_message"]
    message = collected[-1]
    normal = process_records([
        SimpleNamespace(integration_id=1, kind=message["kind"], resource_key=message["resource_key"],
                        external_id=message["external_id"], payload=message["payload"])
    ], SimpleNamespace(configuration={"account": "tenant"}))[0]
    assert normal["actor"] == "user-1"
    assert normal["details"]["author_name"] == "Member"
    assert normal["title"] == "Fix BACK1-5"


def test_jira_site_snapshot_with_shared_board():
    calls = []

    class Jira:
        def base_url(self):
            return "https://example.atlassian.net"

        def authentication(self):
            return None

        def get(self, url, auth, params):
            if url.endswith("/project/search"):
                return {"isLast": True, "values": [
                    {"id": "1", "name": "Core"}, {"id": "2", "name": "Web"}
                ]}
            if url.endswith("/search/jql"):
                project = params["jql"].split()[2]
                category = "done" if project == "1" else "indeterminate"
                return {"issues": [{
                    "id": project, "key": f"DEMO-{project}",
                    "fields": {
                        "summary": "Review",
                        "status": {"name": "Review", "statusCategory": {"key": category}}
                    }
                }]}
            if url.endswith("/board"):
                calls.append("boards")
                return {"isLast": True, "values": [{"id": 8, "name": "Shared"}]}
            assert url.endswith("/board/8/issue")
            token = params.get("nextPageToken")
            calls.append(token)
            if token is None:
                return {"issues": [{"id": "1"}], "nextPageToken": "second"}
            return {"issues": [{"id": "2"}], "isLast": True}

    provider = Jira()
    raw = [SimpleNamespace(integration_id=1, **row) for row in collect_jira(provider)]
    assert calls == ["boards", None, "second"]
    integration = SimpleNamespace(configuration={"account": provider.base_url()})
    records = process_records(raw, integration)
    assert len(records) == 5
    issues = [r["details"] for r in records if r["kind"] == "jira_issue"]
    assert [r["status_category"] for r in issues] == ["done", "indeterminate"]
    assert [r["board_ids"] for r in issues] == [["8"], ["8"]]


@pytest.mark.parametrize("token", [None, "repeated"])
def test_jira_rejects_incomplete_board_pages(token):
    provider = SimpleNamespace(
        base_url=lambda: "https://example.atlassian.net",
        authentication=lambda: None,
        get=lambda *args, **kwargs: {
            "issues": [], "isLast": False, "nextPageToken": token
        }
    )
    with pytest.raises(ProviderError, match="page token"):
        list(jira_board_issues(provider, "8"))


def test_duplicate_commit_processing():

    payload = {
        "sha": "abc123",
        "commit": {
            "message": "Fix login",
            "author": {
                "name": "Developer",
                "date": "2026-12-01T10:00:00Z"
            }
        }
    }

    rows = [
        SimpleNamespace(
            integration_id=1,
            kind="github_commit",
            resource_key=f"repo:1:branch:{branch}",
            external_id="abc123",
            payload=payload
        )
        for branch in ["main", "develop"]
    ]

    records = process_records(
        rows, SimpleNamespace()
    )

    assert len(records) == 1

    assert records[0]["details"]["branches"] == [
        "develop", "main"
    ]


def test_calendar_excludes_private_confidential_and_cancelled_events_before_storage():
    def get(url, headers, params=None):
        if not url.endswith("/events"):
            return {"summary": "Shared"}
        if params.get("pageToken") == "second":
            return {"accessRole": "reader", "items": [{"id": "visible"}]}
        return {
            "accessRole": "reader", "nextPageToken": "second",
            "items": [
                {"id": "a", "visibility": "private"},
                {"id": "b", "visibility": "confidential"},
                {"id": "c", "status": "cancelled"}
            ]
        }

    provider = SimpleNamespace(
        config={"account": "shared@group.calendar.google.com"},
        get=get, access_token=lambda: "test"
    )
    rows = list(collect_calendar(provider))
    assert [row["kind"] for row in rows] == ["calendar_resource", "calendar_event"]
    assert rows[1]["external_id"] == "visible"


def test_calendar_processing():

    raw = SimpleNamespace(
        integration_id=3,
        kind="calendar_event",
        resource_key="calendar:engineering",
        external_id="event1",
        payload={
            "summary": "Sprint planning",
            "status": "confirmed",
            "start": {"date": "2026-12-20"},
            "end": {"date": "2026-12-21"}
        }
    )

    result = process_records(
        [raw], SimpleNamespace()
    )[0]

    assert result["title"] == "Sprint planning"

    assert result["details"]["all_day"] is True




def test_provider_retries_temporary_failure(monkeypatch):

    monkeypatch.setattr(base, "sleep", lambda _: None)

    attempts = []

    def handler(request):

        attempts.append(1)

        if len(attempts) == 1:
            return httpx.Response(503)

        return httpx.Response(200, json={"ok": True})

    provider = GitHubProvider({"account": "demo"})

    with httpx.Client(
        transport=httpx.MockTransport(handler)
    ) as client:

        result = provider.request(
            client,
            "https://api.github.com/test",
            None, None, None
        )

    assert result == {"ok": True}
    assert len(attempts) == 2


def test_provider_does_not_retry_invalid_credentials():

    attempts = []

    def handler(request):

        attempts.append(1)

        return httpx.Response(401)

    provider = GitHubProvider({"account": "demo"})

    with httpx.Client(
        transport=httpx.MockTransport(handler)
    ) as client:

        with pytest.raises(ProviderError):

            provider.request(
                client,
                "https://api.github.com/test",
                None, None, None
            )

    assert len(attempts) == 1
