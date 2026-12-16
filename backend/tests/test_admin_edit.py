from app.main import app
from app.database import get_db
from app.models import TeamResourceAccess, ExternalIdentity


def admin(client):
    client.post("/api/auth/google", json={"credential": "admin"})


def test_edit_names_user_and_role(client):
    admin(client)
    org = client.post("/api/admin/organisations", json={"name": "Old"}).json()["id"]
    team = client.post("/api/admin/teams", json={"name": "Old", "organisation_id": org}).json()["id"]
    user = client.post("/api/admin/invite", json={
        "name": "Member", "email": "member@gmail.com", "team_id": team, "role": "member"
    }).json()["user_id"]
    for path in [f"/organisations/{org}", f"/teams/{team}"]:
        assert client.patch("/api/admin" + path, json={"name": "New"}).status_code == 200
        assert client.patch("/api/admin" + path, json={"name": "   "}).status_code == 422
    assert client.patch(f"/api/admin/users/{user}", json={"name": "Renamed", "email": "member@gmail.com"}).status_code == 200
    assert client.patch(f"/api/admin/memberships/{user}/{team}", json={"role": "manager"}).status_code == 200
    assert client.get("/api/admin/memberships").json()[0]["role"] == "manager"
    assert client.delete(f"/api/admin/memberships/{user}/{team}").status_code == 200
    client.post("/api/auth/google", json={"credential": "member"})
    assert client.patch(f"/api/admin/teams/{team}", json={"name": "Hack"}).status_code == 403
    assert client.get("/api/admin/access/review").status_code == 403


def test_email_change_revokes_session_and_identity_binding(client):
    client.post("/api/auth/google", json={"credential": "member"})
    user = client.get("/api/auth/me").json()["id"]
    token = client.cookies["datahub_session"]
    client.cookies.clear()
    admin(client)
    assert client.patch(f"/api/admin/users/{user}", json={"name": "Member", "email": "changed@gmail.com"}).status_code == 200
    client.cookies.clear()
    client.cookies.set("datahub_session", token)
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/google", json={"credential": "member"}).status_code == 403
