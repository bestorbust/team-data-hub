from cryptography.fernet import Fernet

from app.models import Integration
import app.api.integrations as integrations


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

    assert "test-secret-token" not in response.tex 