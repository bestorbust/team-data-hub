import os

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app.models import Role, User

import app.api.auth as auth


@pytest.fixture
def test_database():
    # Only opt into PostgreSQL on an explicitly configured local test database.
    # It must be empty and migrated. Roll back each case, including API commits.
    url = os.getenv("DATAHUB_TEST_DATABASE_URL")
    if url:
        target = make_url(url)
        if (target.get_backend_name() != "postgresql"
                or target.host not in {"localhost", "127.0.0.1"}
                or target.database != "datahub_test"):
            raise ValueError("Expected local PostgreSQL database datahub_test")
        engine = create_engine(target)
        try:
            with engine.connect() as connection:
                transaction = connection.begin()
                try:
                    yield connection
                finally:
                    transaction.rollback()
        finally:
            engine.dispose()
        return

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def client(monkeypatch, test_database):

    def session():
        return Session(test_database, join_transaction_mode="create_savepoint")

    with session() as db:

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

        with session() as db:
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
