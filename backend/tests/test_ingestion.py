from types import SimpleNamespace

from app.integrations.collector import github_pages
from app.integrations.processor import process_records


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

    import httpx
import pytest

from app.integrations.github import GitHubProvider
from app.integrations.base import ProviderError

import app.integrations.base as base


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