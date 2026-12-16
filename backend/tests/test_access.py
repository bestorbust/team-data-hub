import pytest

from app.main import app
from app.database import get_db
from app.models import Integration, ProviderRecord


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