import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app.models import Role, User

import app.api.auth as auth


@pytest.fixture
def client(monkeypatch):

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)

    with Session(engine) as db:

        db.add_all([
            Role(id="admin"),
            Role(id="manager"),
            Role(id="member")
        ])

        db.flush()

        db.add_all([
            User(
                name="Admin",
                email="admin@gmail.com",
                platform_role="admin",
                is_active=True
            ),
            User(
                name="Member",
                email="member@gmail.com",
                is_active=True
            )
        ])

        db.commit()

    def override_db():

        with Session(engine) as db:
            yield db

    def fake_google(credential):

        return {
            "sub": credential,
            "email": f"{credential}@gmail.com",
            "email_verified": True
        }

    monkeypatch.setattr(
        auth,
        "verify_google_token",
        fake_google
    )

    monkeypatch.setenv("APP_ENV", "development")

    app.dependency_overrides[get_db] = override_db

    try:

        with TestClient(
            app,
            headers={"X-DataHub-Request": "1"}
        ) as test_client:

            yield test_client

    finally:

        app.dependency_overrides.pop(get_db, None)

        engine.dispose()