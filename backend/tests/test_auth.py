from cryptography.fernet import Fernet

from app.main import app
from app.database import get_db
from app.models import Integration, User, OrganisationMembership, TeamMembership

import app.api.integrations as integrations


def test_login_required(client):

    assert client.get(
        "/api/auth/me"
    ).status_code == 401


def test_uninvited_user(client):

    response = client.post(
        "/api/auth/google",
        json={"credential": "unknown"}
    )

    assert response.status_code == 403


def test_admin_login(client):

    response = client.post(
        "/api/auth/google",
        json={"credential": "admin"}
    )

    assert response.status_code == 200

    profile = client.get("/api/auth/me").json()

    assert profile["platform_role"] == "admin"


def test_member_cannot_create_organisation(client):

    client.post(
        "/api/auth/google",
        json={"credential": "member"}
    )

    response = client.post(
        "/api/admin/organisations",
        json={"name": "DataHub"}
    )

    assert response.status_code == 403


def test_admin_can_create_organisation(client):

    client.post(
        "/api/auth/google",
        json={"credential": "admin"}
    )

    response = client.post(
        "/api/admin/organisations",
        json={"name": "DataHub"}
    )

    assert response.status_code == 201


def test_logout(client):

    client.post(
        "/api/auth/google",
        json={"credential": "admin"}
    )

    client.post("/api/auth/logout")

    assert client.get(
        "/api/auth/me"
    ).status_code == 401


def test_disabled_account_cannot_reuse_old_session_after_reactivation(client):
    client.post("/api/auth/google", json={"credential": "member"})
    user_id = client.get("/api/auth/me").json()["id"]
    member_session = client.cookies["datahub_session"]
    client.cookies.clear()
    client.post("/api/auth/google", json={"credential": "admin"})
    for active in (False, True):
        response = client.patch(
            f"/api/admin/users/{user_id}/status", json={"is_active": active}
        )
        assert response.status_code == 200
    client.cookies.clear()
    client.cookies.set("datahub_session", member_session)
    assert client.get("/api/auth/me").status_code == 401


def test_admin_can_reach_users_and_memberships_after_first_100(client):
    client.post("/api/auth/google", json={"credential": "admin"})
    org_id = client.post("/api/admin/organisations", json={"name": "Demo"}).json()["id"]
    team_id = client.post(
        "/api/admin/teams", json={"name": "Team", "organisation_id": org_id}
    ).json()["id"]
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        people = [User(name=f"User {i}", email=f"user{i}@example.org") for i in range(101)]
        db.add_all(people)
        db.flush()
        db.add_all([
            OrganisationMembership(user_id=user.id, organisation_id=org_id)
            for user in people
        ])
        db.flush()
        db.add_all([
            TeamMembership(user_id=user.id, team_id=team_id, organisation_id=org_id, role_id="member")
            for user in people
        ])
        db.commit()
    finally:
        generator.close()

    users = client.get("/api/admin/users?offset=100&limit=10").json()
    memberships = client.get("/api/admin/memberships?offset=100&limit=10").json()
    assert len(users) == 3
    assert len(memberships) == 1
    assert users[-1]["id"] == memberships[0]["user_id"]
    assert users[-1]["email"] == "user100@example.org"
    assert client.get("/api/admin/users?limit=0").status_code == 422


def test_missing_csrf_header(client):

    client.headers.pop("X-DataHub-Request")

    response = client.post(
        "/api/auth/google",
        json={"credential": "admin"}
    )

    assert response.status_code == 403


def test_connect_provider(client, monkeypatch):

    monkeypatch.setenv(
        "INTEGRATION_ENCRYPTION_KEY",
        Fernet.generate_key().decode()
    )

    class FakeProvider:

        def probe(self):
            return {"message": "Connection verified"}

    monkeypatch.setattr(
        integrations,
        "get_provider",
        lambda *args: FakeProvider()
    )

    client.post(
        "/api/auth/google",
        json={"credential": "admin"}
    )

    organisation = client.post(
        "/api/admin/organisations",
        json={"name": "DataHub"}
    ).json()

    response = client.post(
        "/api/admin/integrations",
        json={
            "organisation_id": organisation["id"],
            "provider": "github",
            "account": "datahub-demo",
            "token": "test-secret-token"
        }
    )

    assert response.status_code == 200
    assert response.json()["status"] == "connected"

    assert "test-secret-token" not in response.text
    assert "encrypted_token" not in response.json()

    generator = app.dependency_overrides[get_db]()
    db = next(generator)

    try:
        item = db.get(
            Integration, response.json()["id"]
        )

        assert item.encrypted_token != "test-secret-token"

        assert integrations.decrypt_token(
            item.encrypted_token
        ) == "test-secret-token"

    finally:
        generator.close()

    disconnect = client.delete(
        f'/api/admin/integrations/{response.json()["id"]}'
    )

    assert disconnect.status_code == 200

    items = client.get(
        "/api/admin/integrations"
    ).json()

    assert items[0]["is_active"] is False


def test_member_cannot_access_integrations(client):

    client.post(
        "/api/auth/google",
        json={"credential": "member"}
    )

    response = client.get(
        "/api/admin/integrations"
    )

    assert response.status_code == 403


def test_invalid_provider(client):

    client.post(
        "/api/auth/google",
        json={"credential": "admin"}
    )

    response = client.post(
        "/api/admin/integrations",
        json={
            "organisation_id": 1,
            "provider": "unknown",
            "account": "example",
            "token": "test-secret-token"
        }
    )

    assert response.status_code == 422
    assert "test-secret-token" not in response.text


def test_provider_site_has_independent_connections_per_organisation(client, monkeypatch):
    monkeypatch.setenv("INTEGRATION_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(integrations, "get_provider", lambda *args: type(
        "Provider", (), {"probe": lambda self: {"message": "Verified"}}
    )())
    client.post("/api/auth/google", json={"credential": "admin"})
    orgs = [client.post("/api/admin/organisations", json={"name": n}).json()["id"]
            for n in ["First", "Second"]]
    payload = {"provider": "github", "account": "shared-demo", "token": "test-token"}
    sources = [client.post("/api/admin/integrations", json={
        **payload, "organisation_id": org
    }).json() for org in orgs]
    assert sources[0]["id"] != sources[1]["id"]
    again = client.post("/api/admin/integrations", json={
        **payload, "organisation_id": orgs[0]
    }).json()
    assert again["id"] == sources[0]["id"]
    assert client.delete("/api/admin/integrations/" + str(sources[0]["id"])).status_code == 200
    remaining = client.get("/api/admin/integrations").json()
    assert next(s for s in remaining if s["id"] == sources[1]["id"])["is_active"]


def test_login_returns_same_profile_as_session_endpoint(client):
    response = client.post("/api/auth/google", json={"credential": "admin"})
    assert response.status_code == 200
    assert response.json()["profile"] == client.get("/api/auth/me").json()
    assert "httponly" in response.headers["set-cookie"].lower()
    assert response.json()["profile"]["platform_role"] == "admin"


def test_google_transport_failure_is_retryable(monkeypatch):
    from fastapi import HTTPException
    from google.auth.exceptions import TransportError
    import pytest
    from app.api.auth import verify_google_token
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client")
    def unavailable(*args, **kwargs):
        raise TransportError("unavailable")
    monkeypatch.setattr("app.api.auth.id_token.verify_oauth2_token", unavailable)
    with pytest.raises(HTTPException) as error:
        verify_google_token("credential")
    assert error.value.status_code == 503


def test_google_transport_reuses_session_and_bounds_timeout(monkeypatch):
    from app.auth import google_transport
    from threading import local
    monkeypatch.setattr(google_transport, "_transport", local())
    calls = []
    sessions = []
    def transport(session):
        sessions.append(session)
        return lambda **kwargs: calls.append(kwargs)
    monkeypatch.setattr(google_transport.google_requests, "Request", transport)
    for _ in range(2):
        google_transport.google_request("https://www.googleapis.com/oauth2/v1/certs")
    assert len(sessions) == 1
    assert all(call["timeout"] == 5 for call in calls)
