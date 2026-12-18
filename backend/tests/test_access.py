from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json

import pytest
from sqlalchemy import select

from app.main import app
from app.database import get_db
from app.models import Integration, ProviderRecord, TeamResourceAccess, ExternalIdentity


@pytest.fixture
def demo_access(client):

    client.post(
        "/api/auth/google",
        json={"credential": "admin"}
    )

    admin = client.get("/api/auth/me").json()

    orgs = [
        client.post(
            "/api/admin/organisations",
            json={"name": name}
        ).json()["id"]
        for name in ["DataHub", "DataHub2"]
    ]

    teams = [
        client.post(
            "/api/admin/teams",
            json={
                "name": "Engineering",
                "organisation_id": org_id
            }
        ).json()["id"]
        for org_id in orgs
    ]

    member = client.post(
        "/api/admin/invite",
        json={
            "name": "Member",
            "email": "member@gmail.com",
            "team_id": teams[0],
            "role": "member"
        }
    ).json()["user_id"]

    client.post(
        "/api/admin/invite",
        json={
            "name": "Manager",
            "email": "manager@gmail.com",
            "team_id": teams[0],
            "role": "manager"
        }
    )

    client.post(
        "/api/admin/invite",
        json={
            "name": "Outsider",
            "email": "outsider@gmail.com",
            "team_id": teams[1],
            "role": "member"
        }
    )

    generator = app.dependency_overrides[get_db]()
    db = next(generator)

    try:

        ids = []
        resources = []

        for index, org_id in enumerate(orgs):

            integration = Integration(
                organisation_id=org_id,
                provider="github",
                external_key=f"demo-{index}",
                configuration={"account": f"demo-{index}"},
                created_by=admin["id"],
                is_active=True,
                status="synced"
            )

            db.add(integration)
            db.flush()

            ids.append(integration.id)

            resource = ProviderRecord(
                integration_id=integration.id,
                kind="github_repo",
                resource_key="repo:1",
                external_id="1",
                title=f"Repository {index}",
                details={}
            )

            db.add(resource)
            db.flush()

            resources.append(resource.id)

            for actor in ["member-dev", "another-dev"]:

                db.add(
                    ProviderRecord(
                        integration_id=integration.id,
                        kind="github_commit",
                        resource_key="repo:1",
                        external_id=actor,
                        title=f"Org{index}-{actor}",
                        actor=actor,
                        details={}
                    )
                )

        db.commit()

    finally:
        generator.close()

    assert client.post(
        "/api/admin/access/resources",
        json={
            "team_id": teams[0],
            "record_id": resources[0]
        }
    ).status_code == 201

    assert client.post(
        "/api/admin/access/resources",
        json={
            "team_id": teams[1],
            "record_id": resources[1]
        }
    ).status_code == 201

    assert client.post(
        "/api/admin/access/identities",
        json={
            "integration_id": ids[0],
            "user_id": member,
            "external_actor": "member-dev"
        }
    ).status_code == 201

    return {
        "teams": teams,
        "resources": resources,
        "integrations": ids,
        "admin": admin["id"],
        "member": member,
        "orgs": orgs
    }


def login(client, account):

    response = client.post(
        "/api/auth/google",
        json={"credential": account}
    )

    assert response.status_code == 200

def test_workspace_options_are_tenant_scoped(
    client, demo_access
):

    login(client, "manager")

    response = client.get("/api/workspace/options")

    assert response.status_code == 200

    data = response.json()

    assert {
        org["id"]
        for org in data["organisations"]
    } == {demo_access["orgs"][0]}

    assert all(
        resource["organisation_id"]
        == demo_access["orgs"][0]
        for resource in data["resources"]
    )


def test_unauthorised_team_filter(
    client, demo_access
):

    login(client, "manager")

    response = client.get(
        "/api/workspace/records",
        params={
            "team_id": demo_access["teams"][1]
        }
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_workspace_contains_readable_names(
    client, demo_access
):

    response = client.get("/api/workspace/records")

    assert response.status_code == 200

    for item in response.json()["items"]:

        assert item["organisation_name"]
        assert item["resource_name"]

        
def titles(client, **params):

    response = client.get(
        "/api/workspace/records",
        params=params
    )

    assert response.status_code == 200

    return {
        item["title"]
        for item in response.json()["items"]
    }


def test_admin_sees_all_records(client, demo_access):

    assert len(titles(client)) == 4


def test_manager_sees_only_team_records(client, demo_access):

    login(client, "manager")

    assert titles(client) == {
        "Org0-member-dev",
        "Org0-another-dev"
    }


def test_member_sees_only_personal_records(client, demo_access):

    login(client, "member")

    assert titles(client) == {
        "Org0-member-dev"
    }


def test_cross_organisation_query_denied(client, demo_access):

    login(client, "manager")

    assert titles(
        client,
        organisation_id=demo_access["orgs"][1]
    ) == set()


def test_unmapped_identity_has_no_records(client, demo_access):

    login(client, "outsider")

    assert titles(client) == set()


def test_cross_organisation_mapping_denied(client, demo_access):

    response = client.post(
        "/api/admin/access/resources",
        json={
            "team_id": demo_access["teams"][1],
            "record_id": demo_access["resources"][0]
        }
    )

    assert response.status_code == 403


def test_manager_cannot_change_access(client, demo_access):

    login(client, "manager")

    response = client.post(
        "/api/admin/access/resources",
        json={
            "team_id": demo_access["teams"][0],
            "record_id": demo_access["resources"][0]
        }
    )

    assert response.status_code == 403


def test_branch_filters_and_summaries_obey_personal_access(client, demo_access):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        for row in db.scalars(select(ProviderRecord).where(ProviderRecord.kind == "github_commit")):
            row.details = {"branches": ["main", row.title]}
        db.add(ProviderRecord(
            integration_id=demo_access["integrations"][0],
            kind="github_pr", resource_key="repo:1", external_id="1",
            title="Release", actor="Member-Dev", status="open",
            details={"source_branch": "release", "target_branch": "main"}
        ))
        db.commit()
    finally:
        generator.close()

    login(client, "member")
    facets = client.get("/api/workspace/facets?provider=github").json()
    assert facets["branches"] == ["Org0-member-dev", "main", "release"]
    assert titles(client, branch="release") == {"Release"}
    assert titles(client, branch="Org0-another-dev") == set()
    page = client.get("/api/workspace/records?branch=main&limit=1").json()
    assert len(page["items"]) == 1 and page["has_more"]
    assert page["counts"] == {"github_commit": 1, "github_pr": 1}
    assert sum(s["count"] for s in page["summary"]["status_counts"]) == 2


def test_jira_facets_board_scope_dates_and_completion(client, demo_access):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        ids = []
        for index, org_id in enumerate(demo_access["orgs"]):
            integration = Integration(
                organisation_id=org_id, provider="jira", external_key=f"site-{index}",
                configuration={"account": f"site-{index}"}, created_by=demo_access["admin"]
            )
            db.add(integration)
            db.flush()
            ids.append(integration.id)
            db.add(TeamResourceAccess(
                organisation_id=org_id, integration_id=integration.id,
                team_id=demo_access["teams"][index], resource_key="project:3"
            ))
            db.add(ProviderRecord(
                integration_id=integration.id, kind="jira_board", resource_key="board:9",
                external_id="9", title=f"Board {index}", details={}
            ))
            for day, category in enumerate(["done", "new", None], start=1):
                db.add(ProviderRecord(
                    integration_id=integration.id, kind="jira_issue", resource_key="project:3",
                    external_id=str(day), title=f"Task {index}-{day}", status="Custom",
                    occurred_at=datetime(2026, 1, day, 23, 59, 59, tzinfo=timezone.utc),
                    actor=f"id-{index}", details={
                        "assignee": f"Person {index}", "priority": f"P{index}",
                        "status_category": category, "board_ids": ["9"] if day != 3 else []
                    }
                ))
        db.commit()
    finally:
        generator.close()

    board = f"{ids[0]}:9"
    assert titles(client, board=board) == {"Task 0-1", "Task 0-2"}
    login(client, "manager")
    facets = client.get("/api/workspace/facets?provider=jira").json()
    assert facets["boards"] == [{"label": "DataHub / Board 0", "value": board}]
    assert facets["priorities"] == ["P0"]
    assert facets["assignees"] == [{"label": "Person 0", "value": "id-0"}]
    assert titles(client, board=f"{ids[1]}:9") == set()
    assert titles(client, board=board, date_from="2026-01-02", date_to="2026-01-02",
                  priority="P0", status="Custom", assignee="id-0") == {"Task 0-2"}
    summary = client.get("/api/workspace/records?provider=jira&limit=1").json()["summary"]
    assert summary["jira_done"] == 1
    assert summary["jira_classified"] == 2
    assert summary["daily_counts"][-1] == {"day": "2026-01-03", "count": 1}


def test_calendar_attendee_access_and_upcoming_count(client, demo_access):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        org_id = demo_access["orgs"][0]
        integration = Integration(
            organisation_id=org_id, provider="calendar", external_key="events",
            configuration={"account": "events"}, created_by=demo_access["admin"]
        )
        db.add(integration)
        db.flush()
        db.add(TeamResourceAccess(
            organisation_id=org_id, integration_id=integration.id,
            team_id=demo_access["teams"][0], resource_key="calendar:events"
        ))
        db.add(ExternalIdentity(
            organisation_id=org_id, integration_id=integration.id,
            user_id=demo_access["member"], external_actor="member@example.org"
        ))
        for name, day, attendee in [
            ("Yesterday", -1, "member"), ("Tomorrow", 1, "Member"), ("Other", 2, "other")
        ]:
            db.add(ProviderRecord(
                integration_id=integration.id, kind="calendar_event", resource_key="calendar:events",
                external_id=name, title=name, actor="organiser@example.org",
                occurred_at=datetime.now(timezone.utc) + timedelta(days=day),
                details={"attendees": [{"email": f"{attendee}@example.org"}]}
            ))
        db.commit()
    finally:
        generator.close()

    login(client, "member")
    response = client.get("/api/workspace/records?provider=calendar").json()
    assert response["total"] == 2
    assert response["summary"]["calendar_upcoming"] == 1
    assert all("attendees" not in row["details"] for row in response["items"])
    assert titles(client, upcoming=True) == {"Tomorrow"}


@pytest.mark.parametrize("params", [
    {"board": "not-a-board"}, {"board": "0:1"},
    {"date_from": "2026-02-01", "date_to": "2026-01-01"}
])
def test_invalid_activity_filters(client, params):
    login(client, "admin")
    assert client.get("/api/workspace/records", params=params).status_code == 422


@pytest.fixture
def insight_team(demo_access):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    now = datetime.now(timezone.utc)
    org, team, github = (demo_access[k][0] for k in ("orgs", "teams", "integrations"))
    try:
        def add_source(provider, resource):
            source = Integration(
                provider=provider, organisation_id=org, configuration={"account": resource},
                external_key=resource, status="synced", created_by=demo_access["admin"]
            )
            db.add(source)
            db.flush()
            db.add(TeamResourceAccess(
                organisation_id=org, team_id=team, integration_id=source.id, resource_key=resource
            ))
            db.add(ExternalIdentity(
                organisation_id=org, user_id=demo_access["member"],
                integration_id=source.id, external_actor="member-dev"
            ))
            return source.id

        jira = add_source("jira", "project:1")
        calendar = add_source("calendar", "calendar:team")

        def add(source, kind, title, days, details, status=None, actor="member-dev"):
            db.add(ProviderRecord(
                integration_id=source, resource_key={
                    jira: "project:1", github: "repo:1", calendar: "calendar:team"
                }[source],
                kind=kind, external_id=title, title=title, status=status, actor=actor,
                occurred_at=now + timedelta(days=days), details=details
            ))

        for index, (category, days) in enumerate([
            ("indeterminate", -2), ("done", -2), ("new", 0), (None, -4)
        ], 1):
            add(jira, "jira_issue", f"Task {index}", -12, {
                "key": f"BACK1-{index}", "status_category": category, "assignee": "Dev User",
                "due_date": (now.date() + timedelta(days=days)).isoformat(),
            }, "Custom status")
        add(github, "github_commit", "Fix back1-1 and BACK1-1", -1, {})
        add(github, "github_commit", "No link BACK1-10 or XBACK1-1", -1, {})
        add(github, "github_pr", "Improve refresh", -8, {
            "source_branch": "fix/BACK1-1-refresh", "review_requested": True
        }, "open")
        add(github, "github_pr", "Draft", -12, {"draft": True}, "open")
        add(github, "github_pr", "Closed", -11, {}, "closed")
        add(github, "github_pr", "New", -1, {}, "open")
        add(github, "github_pr", "BACK1-1 manager only", -20, {}, "open", "someone-else")
        add(calendar, "calendar_event", "Sprint BACK1-1", 1, {
            "attendees": [{"email": "private@example.org"}]
        })
        add(calendar, "calendar_event", "Too late", 8, {})
        add(calendar, "calendar_event", "Yesterday", -1, {})
        add(calendar, "calendar_event", "Cancelled", 1, {}, "cancelled")
        db.commit()
        return team
    finally:
        generator.close()


def test_insights_link_only_visible_records_and_apply_time_windows(client, insight_team):
    login(client, "member")
    response = client.get("/api/workspace/insights", params={"team_id": insight_team})
    assert response.status_code == 200
    assert "manager only" not in response.text and "private@example.org" not in response.text
    data = response.json()
    assert data["overdue"]["total"] == 1
    issue = data["overdue"]["items"][0]
    assert (issue["key"], issue["days"], issue["related_count"]) == ("BACK1-1", 2, 2)
    assert data["unclassified"] == 1
    assert data["pending"]["total"] == 1
    assert data["pending"]["items"][0]["review_requested"] is True
    assert data["linked"]["total"] == 2
    assert data["meetings"]["total"] == 1
    assert data["meetings"]["items"][0]["related"][0]["title"] == "Task 1"
    assert data["linked"]["items"][0]["related_count"] == 1


def test_insights_enforce_team_and_role_boundaries(client, insight_team, demo_access):
    endpoint = "/api/workspace/insights"
    assert client.get(endpoint).status_code == 422
    for user in ["admin", "manager"]:
        login(client, user)
        report = client.get(endpoint, params={"team_id": insight_team}).json()
        assert report["pending"]["total"] == 2
        assert report["linked"]["total"] == 3
        assert report["pending"]["items"][0]["review_requested"] is False
    login(client, "outsider")
    report = client.get(endpoint, params={"team_id": insight_team}).json()
    assert report["sources"] == []
    for section in ("pending", "overdue", "meetings", "linked"):
        assert report[section] == {"total": 0, "items": []}
    client.post("/api/auth/logout")
    assert client.get(endpoint, params={"team_id": insight_team}).status_code == 401


def test_insights_agenda_preserves_each_meeting_start_and_date_only_deadlines(client, insight_team):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        calendar = db.scalar(select(ProviderRecord).where(
            ProviderRecord.kind == "calendar_event",
            ProviderRecord.title == "Sprint BACK1-1",
        ))
        db.add(ProviderRecord(
            integration_id=calendar.integration_id,
            resource_key=calendar.resource_key,
            kind="calendar_event", external_id="Second meeting", title="Second meeting",
            actor="member-dev", occurred_at=datetime.now(timezone.utc) + timedelta(days=2),
            details={},
        ))
        db.commit()
    finally:
        generator.close()

    login(client, "member")
    report = client.get("/api/workspace/insights", params={"team_id": insight_team}).json()
    starts = {item["id"]: item["occurred_at"] for item in report["meetings"]["items"]}
    meetings = [item for item in report["agenda"]["items"] if item["category"] == "Meeting"]
    assert len(meetings) == 2
    assert len(set(starts.values())) == 2
    for item in meetings:
        assert item["agenda_date"] == starts[item["id"]]
    deadlines = [item for item in report["agenda"]["items"] if item["category"] == "Task deadline"]
    assert deadlines
    assert all(len(item["agenda_date"]) == 10 for item in deadlines)


def test_insights_skip_ambiguous_issue_keys(client, insight_team, demo_access):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        org = demo_access["orgs"][0]
        second = Integration(
            provider="jira", organisation_id=org, configuration={}, external_key="second",
            status="synced", created_by=demo_access["admin"]
        )
        db.add(second)
        db.flush()
        db.add(TeamResourceAccess(
            organisation_id=org, team_id=insight_team, integration_id=second.id,
            resource_key="project:2"
        ))
        db.add(ProviderRecord(
            integration_id=second.id, resource_key="project:2", kind="jira_issue",
            external_id="second", title="Another issue", details={"key": "BACK1-1"}
        ))
        db.commit()
    finally:
        generator.close()
    report = client.get("/api/workspace/insights", params={"team_id": insight_team}).json()
    assert report["linked"]["total"] == 0
    assert report["meetings"]["items"][0]["related"] == []
    assert report["overdue"]["items"][0]["related"] == []


def test_admin_suggestions_include_attendees_and_flag_unseen_identities(client, insight_team, demo_access):
    source = demo_access["integrations"][0]
    response = client.post("/api/admin/access/identities", json={
        "integration_id": source, "user_id": demo_access["member"], "external_actor": "absent"
    })
    assert response.status_code == 201
    info = client.get("/api/admin/access").json()
    assert any(a["label"] == "Dev User" and a["external_actor"] == "member-dev"
               for a in info["actors"])
    assert any(a["external_actor"] == "private@example.org" for a in info["actors"])
    observed = {i["external_actor"]: i["observed"] for i in info["identities"]}
    assert observed["member-dev"] and not observed["absent"]
    login(client, "manager")
    assert client.get("/api/admin/access").status_code == 403


def test_edit_mapping_rejects_cross_tenant_and_preserves_old_assignment(client, demo_access):
    before = client.get("/api/admin/access").json()
    mapping = before["mappings"][0]
    failed = client.patch("/api/admin/access/resources/" + str(mapping["id"]), json={
        "team_id": demo_access["teams"][1], "record_id": demo_access["resources"][0]
    })
    assert failed.status_code == 403
    assert mapping in client.get("/api/admin/access").json()["mappings"]
    identity = before["identities"][0]
    response = client.patch("/api/admin/access/identities/" + str(identity["id"]), json={
        "user_id": identity["user_id"], "integration_id": identity["integration_id"],
        "external_actor": "another-dev"
    })
    assert response.status_code == 200
    review = client.get("/api/admin/access/review").json()
    assert next(r for r in review if r["user_id"] == identity["user_id"])["counts"] == {"github": 1}
    login(client, "member")
    assert titles(client) == {"Org0-another-dev"}


def test_jira_types_are_preserved_and_filtered_after_authorisation(client, insight_team):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        issues = list(db.scalars(select(ProviderRecord).where(ProviderRecord.kind == "jira_issue").order_by(ProviderRecord.id)))
        for issue, type_name in zip(issues, ["Bug", "Task", "Story", "Epic"]):
            issue.details = {**issue.details, "issue_type": type_name}
        db.commit()
    finally:
        generator.close()
    login(client, "member")
    facets = client.get("/api/workspace/facets?provider=jira").json()
    assert facets["issue_types"] == ["Bug", "Epic", "Story", "Task"]
    response = client.get("/api/workspace/records?provider=jira&issue_type=Bug").json()
    assert response["total"] == 1
    assert response["items"][0]["details"]["issue_type"] == "Bug"
    assert response["items"][0]["title"] == "Task 1"
    login(client, "outsider")
    assert client.get("/api/workspace/facets?provider=jira").json()["issue_types"] == []
    assert client.get("/api/workspace/records?issue_type=Bug").json()["total"] == 0


def test_filtered_csv_export_obeys_member_identity_and_tenant_scope(client, demo_access):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        db.add(ProviderRecord(
            integration_id=demo_access["integrations"][0], kind="github_commit",
            resource_key="repo:1", external_id="formula", title=' =HYPERLINK("https://invalid.example")',
            actor="member-dev", details={},
        ))
        db.commit()
    finally:
        generator.close()
    login(client, "member")
    response = client.get("/api/workspace/records/export.csv", params={"provider": "github"})
    assert response.status_code == 200
    assert "Org0-member-dev" in response.text
    assert "Org0-another-dev" not in response.text
    assert "Org1-member-dev" not in response.text
    assert "' =HYPERLINK" in response.text
    assert response.headers["content-disposition"] == "attachment; filename=datahub-activity.csv"


def test_assistant_answers_from_authorised_team_records(client, insight_team):
    login(client, "member")
    response = client.post("/api/workspace/assistant", json={
        "team_id": insight_team, "question": "What is overdue?"
    })
    assert response.status_code == 200
    assert response.json()["items"][0]["key"] == "BACK1-1"
    assert "manager only" not in response.text
    login(client, "outsider")
    response = client.post("/api/workspace/assistant", json={
        "team_id": insight_team, "question": "What is overdue?"
    })
    assert response.json()["items"] == []


@pytest.mark.parametrize(("provider", "kind", "actor", "identity"), [
    ("slack", "slack_message", "U123", "U123"),
    ("teams", "teams_message", "ABC-123", "abc-123"),
])
def test_collaboration_member_and_manager_views_are_scoped(client, demo_access, provider, kind, actor, identity):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        org, team = demo_access["orgs"][0], demo_access["teams"][0]
        source = Integration(
            organisation_id=org, provider=provider, external_key="collab-" + provider,
            configuration={"account": "workspace"}, created_by=demo_access["admin"], status="synced",
        )
        db.add(source)
        db.flush()
        resource = "channel:1"
        db.add(TeamResourceAccess(organisation_id=org, team_id=team,
                                  integration_id=source.id, resource_key=resource))
        db.add(ExternalIdentity(organisation_id=org, integration_id=source.id,
                                user_id=demo_access["member"], external_actor=identity))
        for item_actor in (actor, "OTHER"):
            db.add(ProviderRecord(
                integration_id=source.id, kind=kind, resource_key=resource,
                external_id=item_actor, title="Message by " + item_actor,
                actor=item_actor, details={"author_name": item_actor},
            ))
        db.commit()
    finally:
        generator.close()

    login(client, "member")
    member = client.get("/api/workspace/records", params={"provider": provider}).json()
    assert member["total"] == 1
    assert member["items"][0]["actor"] == actor
    login(client, "manager")
    manager = client.get("/api/workspace/records", params={"provider": provider}).json()
    assert manager["total"] == 2
    login(client, "outsider")
    outsider = client.get("/api/workspace/records", params={"provider": provider}).json()
    assert outsider["total"] == 0


def test_audit_history_is_admin_only_and_webhook_queues_incremental_sync(client, demo_access, monkeypatch):
    assert client.get("/api/admin/audit").status_code == 200
    login(client, "manager")
    assert client.get("/api/admin/audit").status_code == 403

    integration_id = demo_access["integrations"][0]
    secret = "test-webhook-secret"
    from cryptography.fernet import Fernet
    from app.integrations.credentials import encrypt_token
    monkeypatch.setenv("INTEGRATION_ENCRYPTION_KEY", Fernet.generate_key().decode())
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        item = db.get(Integration, integration_id)
        item.webhook_secret_hash = hashlib.sha256(secret.encode()).hexdigest()
        item.webhook_secret_encrypted = encrypt_token(secret)
        db.commit()
    finally:
        generator.close()
    body = json.dumps({"action": "push"}).encode()
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    rejected = client.post(f"/api/webhooks/github/{integration_id}", headers={
        "X-Hub-Signature-256": "sha256=invalid"
    }, content=body)
    assert rejected.status_code == 401
    response = client.post(f"/api/webhooks/github/{integration_id}", headers={
        "X-Hub-Signature-256": signature
    }, content=body)
    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        from app.models import SyncRun
        assert db.get(SyncRun, job["job_id"]).mode == "incremental"
    finally:
        generator.close()


def test_same_provider_site_does_not_combine_organisation_permissions(client, demo_access):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        first, second = [db.get(Integration, i) for i in demo_access["integrations"]]
        second.external_key = first.external_key
        second.configuration = first.configuration
        db.commit()
    finally:
        generator.close()
    login(client, "manager")
    assert titles(client) == {"Org0-member-dev", "Org0-another-dev"}
    assert titles(client, integration_id=demo_access["integrations"][1]) == set()
